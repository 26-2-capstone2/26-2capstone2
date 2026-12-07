
"""Adapt the final pretrained ISL model to a target grid."""

import argparse
import json
import os
import subprocess
import sys

from datetime import datetime
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parent.parent

ISL_ROOT = ROOT / 'isl_routing'

MODEL_ROOT = (
    ISL_ROOT
    / 'models'
    / 'roundTrip_10x10_1204'
)

ADAPT_SCRIPT = (
    ISL_ROOT / 'rl' / 'adapt_rl.py'
)

SAVE_ROOT = (
    ROOT
    / 'gsl_isl_integration'
    / 'results'
    / 'adapted_models'
)

SUPPORTED_GRIDS = {
    (6, 11),
    (20, 20),
    (36, 36)
}


def adapt_isl_model(
    num_planes,
    sats_per_plane,
    model_seed=0,
    episodes=5,
    round_trip=False,
    level_ratio=None
):

    # 1. Validate parameters

    grid = (num_planes, sats_per_plane)

    if grid not in SUPPORTED_GRIDS:
        raise ValueError(
            'Supported grids: 6x11, 20x20, 36x36'
        )

    if model_seed not in (0, 1, 2):
        raise ValueError(
            'Model seed must be 0, 1 or 2'
        )

    if episodes < 1:
        raise ValueError(
            'Episodes must be positive'
        )

    grid_name = (
        f'{num_planes}x{sats_per_plane}'
    )

    topology = f'grid:{grid_name}'

    # 2. Locate the original pretrained model

    source_model = (
        MODEL_ROOT
        / f's{model_seed}'
        / 'model_final.pt'
    ).resolve()

    if not source_model.is_file():
        raise FileNotFoundError(source_model)

    if not ADAPT_SCRIPT.is_file():
        raise FileNotFoundError(ADAPT_SCRIPT)

    # 3. Create a unique adaptation directory

    timestamp = datetime.now().strftime(
        '%Y%m%d_%H%M%S'
    )

    run_name = (
        f'{timestamp}_{uuid4().hex[:8]}'
    )

    run_root = (
        SAVE_ROOT
        / grid_name
        / f's{model_seed}'
        / run_name
    )

    run_root.mkdir(
        parents=True,
        exist_ok=False
    )

    # 4. Configure the original adaptation script

    env = os.environ.copy()

    env['ISL_TOPOLOGY'] = topology

    env['RL_SAVE_ROOT'] = str(
        run_root.resolve()
    )

    env['RL_ADAPT_ROUND_TRIP'] = (
        '1' if round_trip else '0'
    )

    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'

    cmd = [
        sys.executable,
        str(ADAPT_SCRIPT),
        str(source_model),
        str(episodes)
    ]

    if level_ratio is not None:
        cmd.append(level_ratio)

    # 5. Run adaptation

    print('=' * 60)
    print('ISL MODEL ADAPTATION')
    print('=' * 60)

    print('Source model:', source_model)
    print('Target topology:', topology)
    print('Model seed:', model_seed)
    print('Episodes:', episodes)
    print('Round-trip adaptation:', round_trip)
    print('Save directory:', run_root)

    subprocess.run(
        cmd,
        cwd=str(ISL_ROOT),
        env=env,
        check=True
    )

    # 6. Locate the newly adapted model

    models = list(
        run_root.rglob('model_final.pt')
    )

    if len(models) != 1:
        raise RuntimeError(
            f'Expected one adapted model, '
            f'found {len(models)}'
        )

    adapted_model = models[0].resolve()

    if adapted_model.stat().st_size == 0:
        raise RuntimeError(
            'Adapted model is empty'
        )

    model_dir = adapted_model.parent

    required_files = [
        'model_final.pt',
        'train_log.csv',
        'eval_log.csv',
        'run_info.txt'
    ]

    for name in required_files:

        path = model_dir / name

        if not path.is_file():
            raise RuntimeError(
                f'Missing adaptation output: {path}'
            )

    # 7. Validate adaptation logs

    import pandas as pd

    train_log = pd.read_csv(
        model_dir / 'train_log.csv'
    )

    eval_log = pd.read_csv(
        model_dir / 'eval_log.csv'
    )

    if len(train_log) != episodes:
        raise RuntimeError(
            'Adaptation episode count mismatch'
        )

    expected_episodes = list(
        range(1, episodes + 1)
    )

    if train_log['episode'].tolist() != expected_episodes:
        raise RuntimeError(
            'Invalid adaptation episode sequence'
        )

    expected_round_trip = [
        int(round_trip and ep % 2 == 1)
        for ep in expected_episodes
    ]

    if (
        train_log['roundTrip'].tolist()
        != expected_round_trip
    ):
        raise RuntimeError(
            'Round-trip schedule mismatch'
        )

    if set(eval_log['evalIndex']) != {0, 1}:
        raise RuntimeError(
            'Missing before/after validation'
        )

    loss_values = pd.to_numeric(
        train_log['meanLoss'],
        errors='coerce'
    )

    learning_observed = bool(
        loss_values.notna().any()
    )

    if not learning_observed:
        print(
            'WARNING: No recorded training loss. '
            'Actual learning has not been confirmed.'
        )

    # 8. Save integration metadata

    metadata = {
        'source_model': str(source_model),
        'adapted_model': str(adapted_model),
        'training_grid': '10x10',
        'target_grid': grid_name,
        'num_planes': num_planes,
        'sats_per_plane': sats_per_plane,
        'model_seed': model_seed,
        'adaptation_episodes': episodes,
        'round_trip_adaptation': round_trip,
        'level_ratio': level_ratio,
        'learning_observed': learning_observed,
        'evaluation_round_trip': False,
        'evaluation_explore': False,
        'created_at': datetime.now().isoformat()
    }

    metadata_path = (
        run_root / 'adaptation_metadata.json'
    )

    metadata_path.write_text(
        json.dumps(
            metadata,
            indent=2,
            ensure_ascii=False
        ),
        encoding='utf-8'
    )

    # 9. Print result

    print('\n' + '=' * 60)
    print('ADAPTATION RESULT')
    print('=' * 60)

    print('Grid:', grid_name)
    print('Episodes:', len(train_log))
    print('Learning observed:', learning_observed)
    print('Adapted model:', adapted_model)
    print('Metadata:', metadata_path)

    print('Adaptation output validation: PASS')

    print(f'ADAPTED_MODEL={adapted_model}')

    return adapted_model


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        '--num-planes',
        type=int,
        required=True
    )

    parser.add_argument(
        '--sats-per-plane',
        type=int,
        required=True
    )

    parser.add_argument(
        '--model-seed',
        type=int,
        choices=[0, 1, 2],
        default=0
    )

    parser.add_argument(
        '--episodes',
        type=int,
        default=5
    )

    parser.add_argument(
        '--round-trip',
        action='store_true'
    )

    parser.add_argument(
        '--level-ratio',
        default=None
    )

    args = parser.parse_args()

    adapt_isl_model(
        num_planes=args.num_planes,
        sats_per_plane=args.sats_per_plane,
        model_seed=args.model_seed,
        episodes=args.episodes,
        round_trip=args.round_trip,
        level_ratio=args.level_ratio
    )


if __name__ == '__main__':
    main()
