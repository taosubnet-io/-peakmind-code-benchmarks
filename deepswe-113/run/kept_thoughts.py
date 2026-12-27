"""Lets Claude Code keep the model's thoughts when Engy serves the model.

Claude Code speaks Anthropic's Messages format and sends the model's earlier thoughts back with every request. DeepSeek asks for
that ("must be fully passed back ... in all subsequent requests" once tools are used) and its own address for Claude Code keeps
them. Engy's ``/v1/messages`` drops them without a word (27.12.26: the same request counts 386 tokens with and without them;
``/v1/chat/completions`` counts 481 and 386). So the model began to think from the start in every step. Here the same request goes
to ``/v1/chat/completions``, thoughts included, and the answer comes back as the stream Claude Code expects. Nothing else is
changed: no word of the program, its tools or its order."""
import json
import uuid

PATH = "/v1/chat/completions"
STOP = {"stop": "end_turn", "tool_calls": "tool_use", "length": "max_tokens", "content_filter": "refusal"}


def words(content) -> str:
    """Text of a message part: a string, or a list of blocks."""
    if isinstance(content, str):
        return content
    out = []
    for block in content or []:
        if block["type"] == "text":
            out.append(block["text"])
        elif block["type"] == "tool_reference":            # a tool Claude Code loaded later: its definition is in ``tools`` from now on
            out.append(f"Tool loaded: {block.get('tool_name')}")
        else:
            out.append(f"[{block['type']}]")
    return "\n".join(out)


def pictures(content) -> list:
    """Pictures of a message or of a tool's result, as the chat address takes them."""
    out = []
    for block in content if isinstance(content, list) else []:
        if block["type"] == "image":
            s = block["source"]
            out.append(dict(type="image_url", image_url=dict(url=s["url"] if s["type"] == "url" else f"data:{s['media_type']};base64,{s['data']}")))
    return out


def to_chat(body: dict) -> dict:
    said = []
    if body.get("system"):
        said.append(dict(role="system", content=words(body["system"])))
    for m in body["messages"]:
        blocks = m["content"] if isinstance(m["content"], list) else [dict(type="text", text=m["content"])]
        if m["role"] == "assistant":
            row = dict(role="assistant", content="\n".join(b["text"] for b in blocks if b["type"] == "text") or None)
            thoughts = "\n".join(b.get("thinking") or "" for b in blocks if b["type"] == "thinking")
            calls = [dict(id=b["id"], type="function", function=dict(name=b["name"], arguments=json.dumps(b["input"], ensure_ascii=False)))
                     for b in blocks if b["type"] == "tool_use"]
            if thoughts:
                row["reasoning_content"] = thoughts
            if calls:
                row["tool_calls"] = calls
            elif row["content"] is None:
                row["content"] = ""
            said.append(row)
            continue
        if m["role"] == "system":
            said.append(dict(role="system", content=words(m["content"])))
            continue
        shown = []
        for b in blocks:                                   # every result first: the chat address wants them right after the calls
            if b["type"] == "tool_result":
                text = words([x for x in b["content"] if x["type"] != "image"] if isinstance(b.get("content"), list) else b.get("content") or "")
                said.append(dict(role="tool", tool_call_id=b["tool_use_id"], content=("Error: " if b.get("is_error") and not text.startswith(("Error", "<")) else "") + text))
                shown += pictures(b.get("content"))
        text = words([b for b in blocks if b["type"] not in ("tool_result", "image")])
        shown += pictures(blocks)
        if shown:
            said.append(dict(role="user", content=[*([dict(type="text", text=text)] if text else []), *shown]))
        elif text:
            said.append(dict(role="user", content=text))
    chat = dict(model=body["model"], messages=said, max_tokens=body["max_tokens"], stream=True, stream_options=dict(include_usage=True))
    loaded = {x.get("tool_name") for m in body["messages"] for b in (m["content"] if isinstance(m["content"], list) else [])
              if isinstance(b.get("content"), list) for x in b["content"] if x["type"] == "tool_reference"}
    tools = [dict(type="function", function=dict(name=t["name"], description=t.get("description", ""), parameters=t["input_schema"]))
             for t in body.get("tools") or [] if t.get("input_schema") and (not t.get("defer_loading") or t["name"] in loaded)]
    if tools:
        chat["tools"] = tools
        choice = (body.get("tool_choice") or {}).get("type")
        if choice in ("any", "none"):
            chat["tool_choice"] = dict(any="required", none="none")[choice]
        elif choice == "tool":
            chat["tool_choice"] = dict(type="function", function=dict(name=body["tool_choice"]["name"]))
    if (body.get("thinking") or {}).get("type") == "disabled":
        chat["thinking"] = dict(type="disabled")
    elif (body.get("output_config") or {}).get("effort"):
        chat["reasoning_effort"] = body["output_config"]["effort"]
    if body.get("stop_sequences"):
        chat["stop"] = body["stop_sequences"]
    return chat


def read(data: bytes) -> dict:
    """The streamed chat answer as one: thoughts, text, calls, why it ended, usage."""
    got = dict(thoughts="", text="", calls={}, end=None, usage={}, id=None)
    for line in data.split(b"\n"):
        if not line.startswith(b"data:") or line[5:].strip() in (b"", b"[DONE]"):
            continue
        d = json.loads(line[5:])
        if d.get("error"):
            raise ValueError(json.dumps(d["error"])[:300])
        got["id"] = got["id"] or d.get("id")
        got["usage"] = d.get("usage") or got["usage"]
        for c in d.get("choices") or []:
            delta = c.get("delta") or {}
            got["thoughts"] += delta.get("reasoning_content") or ""
            got["text"] += delta.get("content") or ""
            for call in delta.get("tool_calls") or []:
                mine = got["calls"].setdefault(call["index"], dict(id=None, name="", arguments=""))
                mine["id"] = call.get("id") or mine["id"]
                mine["name"] += (call.get("function") or {}).get("name") or ""
                mine["arguments"] += (call.get("function") or {}).get("arguments") or ""
            got["end"] = c.get("finish_reason") or got["end"]
    return got


def usage(u: dict) -> dict:
    more = u.get("prompt_tokens_details") or {}
    cached, fresh = more.get("cached_tokens") or 0, more.get("cache_write_tokens") or 0
    return dict(input_tokens=max(0, (u.get("prompt_tokens") or 0) - cached - fresh), cache_creation_input_tokens=fresh,
                cache_read_input_tokens=cached, output_tokens=u.get("completion_tokens") or 0)


def blocks_of(got: dict) -> list:
    out = [dict(type="thinking", thinking=got["thoughts"], signature="kept_" + uuid.uuid4().hex)] if got["thoughts"] else []
    if got["text"].strip():
        out.append(dict(type="text", text=got["text"]))
    for _, call in sorted(got["calls"].items()):
        out.append(dict(type="tool_use", id=call["id"] or "call_" + uuid.uuid4().hex[:24], name=call["name"], arguments=call["arguments"] or "{}"))
    return out


def to_stream(got: dict, model: str) -> bytes:
    """The answer as Claude Code reads it from an address of its own format."""
    u, out = usage(got["usage"]), []

    def event(kind, **more):
        out.append(f"event: {kind}\ndata: {json.dumps(dict(type=kind, **more), ensure_ascii=False)}\n\n")
    event("message_start", message=dict(id="msg_" + uuid.uuid4().hex[:24], type="message", role="assistant", model=model, content=[], stop_reason=None,
                                        stop_sequence=None, usage={**u, "output_tokens": 0}))
    for i, b in enumerate(blocks_of(got)):
        kind = b["type"]
        event("content_block_start", index=i, content_block={"thinking": dict(type=kind, thinking="", signature=""), "text": dict(type=kind, text=""),
                                                             "tool_use": dict(type=kind, id=b.get("id"), name=b.get("name"), input={})}[kind])
        for delta in {"thinking": [dict(type="thinking_delta", thinking=b.get("thinking")), dict(type="signature_delta", signature=b.get("signature"))],
                      "text": [dict(type="text_delta", text=b.get("text"))], "tool_use": [dict(type="input_json_delta", partial_json=b.get("arguments"))]}[kind]:
            event("content_block_delta", index=i, delta=delta)
        event("content_block_stop", index=i)
    event("message_delta", delta=dict(stop_reason="tool_use" if got["calls"] and got["end"] != "length" else STOP.get(got["end"], "end_turn"), stop_sequence=None), usage=u)
    event("message_stop")
    return "".join(out).encode()


def whole(got: dict, model: str) -> dict:
    """The answer in one piece, for a request that did not ask for a stream."""
    content = [{**{k: v for k, v in b.items() if k != "arguments"}, **({"input": json.loads(b["arguments"])} if b["type"] == "tool_use" else {})} for b in blocks_of(got)]
    return dict(id="msg_" + uuid.uuid4().hex[:24], type="message", role="assistant", model=model, content=content, stop_sequence=None,
                stop_reason="tool_use" if got["calls"] else STOP.get(got["end"], "end_turn"), usage=usage(got["usage"]))
