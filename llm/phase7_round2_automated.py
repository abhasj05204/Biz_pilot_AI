"""Explicitly experimental non-independent round-two mode."""
import argparse
import json
from pathlib import Path

from phase7_round2_plan import prepare_automated
from phase7_round2_train import run_prepared
from phase7_round2_verify import verify_prepared


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    plan=commands.add_parser('plan')
    plan.add_argument('output',type=Path)
    for name in ('train','verify'):
        p=commands.add_parser(name)
        p.add_argument('archive',type=Path)
        p.add_argument('output',type=Path)
    args=parser.parse_args()
    prepared=prepare_automated()
    if args.command=='train':
        run_prepared(args.archive,args.output,prepared)
        return
    result=prepared[-1] if args.command=='plan' else verify_prepared(args.archive,prepared)
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)


if __name__=='__main__':
    main()
