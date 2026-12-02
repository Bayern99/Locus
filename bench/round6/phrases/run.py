"""Run a fresh comparison for one published case and retain its exact answer."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from engine import diagrams, reasons, parallel_reading
from engine.catalog import read_json
from engine.releases import write_json

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("case", choices=("oracle", "routes", "zither"))
parser.add_argument("--verify", action="store_true", help="Validate the saved comparison without a fresh model call")
parser.add_argument("--used-only", action="store_true", help="Use only previously cited fragments, as in the first run")
arg = parser.parse_args()
example = read_json(reasons.EXAMPLES / (arg.case + ".json"))
signature = dict(id=example["work"], release=example["release"])
reading = reasons.inspect(signature, example)
answer = reading["answer"]
refs = reading["refs"] if arg.used_only else reasons.packet(signature, example["selection"])[1]
output = HERE / (arg.case + ".json")

if arg.verify:
    parallel_reading.validate(answer, refs, read_json(output)["phrases"])
    print("Verified", arg.case)
else:
    if output.exists():
        parser.error(f"{output.name} already exists. Move it aside to generate a fresh comparison.")
    generate = diagrams.call
    raw_path = HERE / (arg.case + "-draft.json")
    if raw_path.exists():
        parser.error(f"{raw_path.name} already exists. Move it aside to record a new draft.")

    def record(guide, data, schema):
        phrases, stats = generate(guide, data, schema)
        write_json(raw_path, dict(phrases=phrases, phraseStats=stats))
        return phrases, stats

    diagrams.call = record
    result = parallel_reading.build(answer, refs)
    write_json(output, result)
    print("Generated", arg.case)
