from collections.abc import Mapping


def readable_errors(detail):
    """Flatten Django REST Framework error trees into user-facing strings."""
    if isinstance(detail, Mapping):
        messages = []
        for key, value in detail.items():
            label = '' if key in ('non_field_errors', 'detail') else str(key).replace('_', ' ').capitalize()
            for message in readable_errors(value):
                messages.append(f'{label} — {message}' if label else message)
        return messages
    if isinstance(detail, (list, tuple)):
        return [message for value in detail for message in readable_errors(value)]
    return [str(detail)] if detail is not None else []
