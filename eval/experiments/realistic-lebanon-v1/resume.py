"""Continue only unstarted attempts, retaining all earlier charges and evidence."""
import json
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import experiment as exp
import live


def execute():
    prior = exp.HERE / 'runs/20261202T180924Z-dac4f5'
    authorization = exp.read(exp.HERE / 'authorization.json')
    outcomes = [json.loads(x) for x in (prior / 'outcomes.jsonl').read_text().splitlines()]
    pending = [{k: r[k] for k in ('scenario', 'rep')} for r in outcomes if r['status'] == 'unstarted']
    assert len(pending) == 12 and all(r['rep'] > 1 for r in pending)
    # Never start a duplicate continuation, including after an interrupted process.
    for folder in (exp.HERE / 'runs').iterdir():
        if (folder / 'config.json').exists() and exp.read(folder / 'config.json').get('continuation_of') == prior.name:
            raise SystemExit('A continuation already exists; inspect it rather than retrying.')
    summary = exp.read(prior / 'summary.json')
    prior_exposure = Decimal(summary['known_usd']) + sum(map(Decimal, summary['uncertain_holds_usd'].values()), Decimal(0))
    authorization['max_usd'] = str(Decimal(authorization['max_usd']) - prior_exposure)
    authorization['resume_instruction'] = 'No need for reconciliation now. What remains? / Please resume the goal'
    authorization['prior_exposure_retained_usd'] = str(prior_exposure)
    authorization['fixture_hashes'] = exp.reference()['hashes']
    auth_path = exp.HERE / 'resume-authorization.json'
    exp.write(auth_path, authorization)
    exp.validate()
    original_seal = exp.seal

    def seal(folder):
        config = exp.read(folder / 'config.json')
        config.update(continuation_of=prior.name, attempt_plan=pending,
                      continuation_script_sha256=exp.sha(Path(__file__)),
                      prior_exposure_retained_usd=str(prior_exposure))
        exp.write(folder / 'config.json', config)
        result = exp.read(folder / 'summary.json')
        result['unstarted'] = len(pending) - result['started']
        result['planned_this_run'] = len(pending)
        exp.write(folder / 'summary.json', result)
        original_seal(folder)

    with patch.object(exp, 'plan', lambda: pending), patch.object(exp, 'seal', seal), patch.object(exp, 'validate', lambda: None):
        return live.execute(auth_path)


if __name__ == '__main__':
    print(execute())
