
import json
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parent.parent

ADAPT_ROOT = (
    ROOT
    / 'gsl_isl_integration'
    / 'results'
    / 'adapted_models'
    / '6x11'
    / 's0'
    / '20261205_113823_b2ac7e0f'
)


def collect_tensors(obj, prefix=''):

    tensors = {}

    if isinstance(obj, torch.Tensor):
        tensors[prefix] = obj.detach().cpu()

    elif isinstance(obj, dict):

        for key, value in obj.items():

            name = (
                f'{prefix}.{key}'
                if prefix
                else str(key)
            )

            tensors.update(
                collect_tensors(value, name)
            )

    elif isinstance(obj, (list, tuple)):

        for i, value in enumerate(obj):

            name = f'{prefix}.{i}'

            tensors.update(
                collect_tensors(value, name)
            )

    return tensors


def main():

    metadata_path = (
        ADAPT_ROOT / 'adaptation_metadata.json'
    )

    metadata = json.loads(
        metadata_path.read_text(
            encoding='utf-8'
        )
    )

    source_path = Path(
        metadata['source_model']
    )

    adapted_path = Path(
        metadata['adapted_model']
    )

    print('=' * 60)
    print('ADAPTED WEIGHT VERIFICATION')
    print('=' * 60)

    print('Source:', source_path)
    print('Adapted:', adapted_path)

    source = torch.load(
        source_path,
        map_location='cpu',
        weights_only=True
    )

    adapted = torch.load(
        adapted_path,
        map_location='cpu',
        weights_only=True
    )

    source_tensors = collect_tensors(source)
    adapted_tensors = collect_tensors(adapted)

    common_keys = sorted(
        set(source_tensors)
        & set(adapted_tensors)
    )

    assert common_keys, (
        'No common tensors found'
    )

    changed_weights = 0
    checked_weights = 0

    for key in common_keys:

        a = source_tensors[key]
        b = adapted_tensors[key]

        if not key.endswith(
            ('.weight', '.bias')
        ):
            continue

        if any(
            word in key.lower()
            for word in ('optimizer', 'optim.')
        ):
            continue

        assert a.shape == b.shape, (
            f'Shape mismatch: {key}'
        )

        assert torch.isfinite(a).all()
        assert torch.isfinite(b).all()

        checked_weights += 1

        changed = not torch.equal(a, b)

        difference = (
            a.double() - b.double()
        ).abs()

        max_diff = difference.max().item()
        mean_diff = difference.mean().item()

        if changed:
            changed_weights += 1

        print(
            f'{key}: '
            f'changed={changed}, '
            f'max_diff={max_diff:.10f}, '
            f'mean_diff={mean_diff:.10f}'
        )

    print('\n' + '=' * 60)

    print(
        'Checked weight tensors:',
        checked_weights
    )

    print(
        'Changed weight tensors:',
        changed_weights
    )

    assert checked_weights > 0, (
        'No neural network weights found'
    )

    assert changed_weights > 0, (
        'Adaptation did not change model weights'
    )

    print('ADAPTED WEIGHT VERIFICATION: PASS')


if __name__ == '__main__':
    main()
