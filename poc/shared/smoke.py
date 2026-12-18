from pathlib import Path
root = Path(__file__).resolve().parents[1]
experiments = list(root.glob('team-*/experiments/*/README.md'))
assert len(experiments) == 22, len(experiments)
print(f'Template OK: {len(experiments)} experiment folders. No feasibility tests executed.')
