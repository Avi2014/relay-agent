"""One private, disposable image build. No AWS SDK, registry push or exposed port."""
import argparse
from pathlib import Path
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
# Read the access key inside the container. It never appears in the build logs.
PROBE = """
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path

assert os.geteuid() != 0, 'Application must run as a non-root user'
base = 'http://127.0.0.1:18875'
for attempt in range(40):
    try:
        with urllib.request.urlopen(base + '/health', timeout=2) as res:
            assert json.load(res)['ok']
            break
    except OSError:
        time.sleep(.5)
else:
    raise SystemExit('Health check timed out')

def cases(key, payload=None):
    body = json.dumps(payload).encode() if payload else None
    request = urllib.request.Request(base + '/api/cases', body, {
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    with urllib.request.urlopen(request, timeout=30) as res:
        return json.load(res)

keys = json.loads(Path('/data/access.json').read_text())
if sys.argv[1] == 'create':
    assert not cases(keys['Alex'])['cases']
    cases(keys['Alex'], {'action': 'create', 'text': 'Incorrect North collection totals'})
    case = cases(keys['Dev'])['cases'][0]
    assert case['status'] == 'Review fix' and case['review']['ready']
    action = {'action':'merge', 'id':case['id'], 'revision':case['revision']}
    try:
        cases(keys['Alex'], action)
    except urllib.error.HTTPError as error:
        assert error.code == 403
    else:
        raise AssertionError('Requester was allowed to merge')
    cases(keys['Dev'], action)
    print('North repair, access checks and Git merge passed.')
case = cases(keys['Alex'])['cases'][0]
assert case['status'] == 'Validate' and case['review']['validation']['pass']
print('Verified saved repair evidence.')
"""


def docker(*args, stdin=None):
    subprocess.run(["docker", *args], cwd=ROOT, input=stdin, text=True, check=True)


def check(build_network="default"):
    name = "relay-test-" + uuid.uuid4().hex[:12]
    image = name + ":local"
    # Only the trusted build step needs package downloads. Runtime stays offline.
    docker("build", "--network", build_network, "--tag", image, ".")
    try:
        docker("run", "--network", "none", "--name", name, "--detach", image)
        try:
            # Keep the test package out of the deployable image.
            docker("cp", "tests", name + ":/tmp/tests")
            docker("exec", name, "python", "--version")
            docker("exec", name, "git", "--version")
            docker("exec", name, "python", "-m", "unittest", "discover", "-s", "/tmp/tests", "-v")
            docker("exec", "-i", name, "python", "-", "create", stdin=PROBE)
            docker("restart", "-t", "2", name)
            # The second probe must read the original case, never silently recreate it.
            docker("exec", "-i", name, "python", "-", "resume", stdin=PROBE)
        finally:
            docker("rm", "--force", "--volumes", name)
    finally:
        docker("image", "rm", image)
    print("RELAY_CONTAINER_OK: health, authorization, Git repair and restart passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-network", choices=["default", "host"], default="default",
                        help="Use host only for a trusted build on an engine without a bridge.")
    check(parser.parse_args().build_network)
