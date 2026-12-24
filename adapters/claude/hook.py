"""Optional event-mode entry point. No routing decisions live in the client."""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))))
sys.path.insert(0, os.path.join(ROOT, ".aef", "checks"))
import route

CLAUDE_FLAGS = (
    '--permission-mode acceptEdits --allowedTools Bash,Read,Write,Edit,Grep,Glob'
)


def launch(ctx, wrapper, prompt, log, execute):
    if not execute:
        route.say(f'(пробный режим) {wrapper} {CLAUDE_FLAGS} -p "$(cat {prompt})"  # log: {log}')
        return
    stage = os.path.basename(prompt)[:-len(".prompt.md")]
    watcher = os.path.join(ctx.root, "adapters", "claude", "stage_exit.py")
    with open(log, "wb") as out:
        subprocess.Popen(
            [sys.executable, "-B", watcher, ctx.outdir, stage, log, prompt,
             "--", wrapper, *CLAUDE_FLAGS.split()],
            cwd=ctx.root, env=ctx.child_env, stdin=subprocess.DEVNULL,
            stdout=out, stderr=subprocess.STDOUT, close_fds=True, start_new_session=True,
        )


if __name__ == "__main__":
    sys.exit(route.main(launch, ROOT))
