"""Resume a saved paper learner and apply one completed outcome. No scheduling."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from online_learning import Learner


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('observation_json')
    p.add_argument('--state',required=True)
    p.add_argument('--as-of',required=True)
    a=p.parse_args()
    path=Path(a.state)
    learner=Learner.restore(json.loads(path.read_text())) if path.exists() else Learner()
    weights=learner.update(json.loads(Path(a.observation_json).read_text()),a.as_of)
    path.parent.mkdir(parents=True,exist_ok=True)
    # Atomic replacement prevents a partially written checkpoint.
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        json.dump(learner.state(),f,indent=2,allow_nan=False)
        f.write('\n')
        name=f.name
    os.replace(name,path)
    print(json.dumps(dict(status='Paper research weights updated; no order generated',weights=weights),indent=2))


if __name__=='__main__':
    main()
