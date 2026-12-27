"""The agent's place in a DeepSWE image, the same for every program: the project of ``/app`` in ``/work/repo`` at its start
commit, the image's tools (they lie in ``/root``, where only root may look) for uid 1000, and the image's own settings: without
DENO_DIR or PYTHONPATH an agent cannot run the tests that the grading runs (27.12.26, cliffy-config-file-parsing)."""

NOT_ITS_OWN = ("HOME", "HOSTNAME", "PWD", "OLDPWD", "SHLVL", "_")             # the room's, not the image's


def settings(said: bytes, path: str) -> dict[str, str]:
    """The image's settings out of what ``env`` said in the room, for a program that names each command's whole environment
    itself; ``path``: its own places, after the image's."""
    found = dict(line.split("=", 1) for line in said.decode(errors="replace").splitlines() if "=" in line)
    found["PATH"] = ":".join(dict.fromkeys(filter(None, f"{found.get('PATH', '')}:{path}".split(":"))))
    return {name: value for name, value in sorted(found.items()) if name not in NOT_ITS_OWN}


def room_script(sha: str, branch: str) -> str:
    """As root in a fresh room. Ends with 3 where it ran already."""
    return f"""set -e
export HOME=/root GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
mkdir -p /work/repo /work/home /run/pk
if [ -e /run/pk/swe-ready ]; then exit 3; fi
git config --global --add safe.directory '*'
cd /app
git config uploadpack.allowAnySHA1InWant true
find /work/repo -mindepth 1 -maxdepth 1 -exec rm -rf -- {{}} +
tar -C /app --exclude=./.git -cf - . | tar -C /work/repo -xf -
cd /work/repo
find . -mindepth 2 -name .git -not -path '*/node_modules/*' -prune -exec rm -rf {{}} +
git init -q -b {branch} .
git config user.name dev
git config user.email dev@localhost
mkdir -p .git/no-hooks
git config core.hooksPath .git/no-hooks
git config core.fsmonitor false
git fetch -q --no-tags --depth=10 file:///app {sha}
git reset -q --mixed FETCH_HEAD
git checkout -q -f
rm -f .git/FETCH_HEAD
mkdir -p .git/info
git ls-files -o --exclude-standard >> .git/info/exclude
rm -rf /app
ln -s /work/repo /app
for d in go .cargo .rustup .local .bun .cache .config .npm; do
  if [ -d /root/$d ] && [ ! -L /work/home/$d ]; then rm -rf /work/home/$d; ln -s /root/$d /work/home/$d; fi
done
for f in /root/go/bin/* /root/.cargo/bin/* /root/.local/bin/* /root/.bun/bin/*; do
  n=/usr/local/bin/$(basename "$f"); if [ -f "$f" ] && [ ! -e "$n" ]; then ln -s "$f" "$n"; fi
done
rm -f /root/.gitconfig
chmod 755 /root
chown -R 1000:1000 /root /work/repo /work/home
for d in "$GOCACHE" "$GOMODCACHE" "$DENO_DIR" "$VIRTUAL_ENV" /data /var/log; do     # four images keep theirs outside of /root, one starts a database
  if [ -d "$d" ]; then chown -R 1000:1000 "$d"; fi
done
touch /run/pk/swe-ready
git --version
"""
