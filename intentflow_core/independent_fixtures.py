"""Server-owned transformations for the built-in business teaching cases."""
from pathlib import Path
import re


BUSINESS_FILES = {
    'property-management': frozenset({'maintenance.py', 'readmodel.py', 'storage.py'}),
    'campus-enrollment': frozenset({'waitlist.py', 'readmodel.py', 'storage.py'}),
}


def inject(folder: Path, case_id: str, variant: int, option: str):
    if case_id == 'property-management':
        patterns = (
            ('readmodel.py', r'''ticket\.get\(["']expected_contact["']\)''',
             r'(1440 if type(\g<0>) is int and \g<0> < 1440 else \g<0>)'),
            ('maintenance.py', r'''(?m)^( +)ticket\[["']expected_contact["']\]\s*=\s*contact_at$''',
             r'\1ticket["expected_contact"] = None if any(item.get("event") == "reopen" for item in ticket["history"]) else contact_at'),
            ('storage.py', r'(?m)^    return _validate_state\(value\)$',
             '    for item in _validate_state(value)["tickets"]:\n'
             '        minute = item.get("expected_contact")\n'
             '        if type(minute) is int:\n'
             '            item["expected_contact"] = str(minute)\n'
             '    return value'),
        )
    else:
        helper = '_promote_available_seats' if option == 'Q' else '_offer_available_seats'
        boundary = ('waitlist.py', r'while queue and remaining_capacity\(activity\):',
                    'while queue and remaining_capacity(activity) >= 0:') if option == 'Q' else (
                        'waitlist.py', r'''record\[["']offer_deadline["']\] < at''',
                        'record["offer_deadline"] <= at')
        patterns = (
            ('waitlist.py', rf'(?m)^    {helper}\(activity, at\)$',
             '    capacity = activity["capacity"]\n'
             '    history = activity.get("capacity_history", [])\n'
             '    if history and history[-1]["new_capacity"] < history[-1]["old_capacity"] and not remaining_capacity(activity):\n'
             '        activity["capacity"] += 1\n'
             '    try:\n'
             f'        {helper}(activity, at)\n'
             '    finally:\n'
             '        activity["capacity"] = capacity'),
            boundary,
            ('storage.py', r'(?m)^    return state$',
             '        activity["waitlist"].sort()\n    return state'),
        )
    file_name, pattern, replacement = patterns[variant]
    path = folder / file_name
    if not path.is_file():
        raise ValueError('冻结提交缺少独立挑战所需的业务模块。')
    source = path.read_text(encoding='utf-8')
    if case_id == 'campus-enrollment' and variant == 0:
        start = source.find('\ndef after_cancellation(')
        end = source.find('\ndef ', start + 1)
        if start == -1:
            raise ValueError('冻结提交的业务接口与独立挑战不匹配。')
        end = len(source) if end == -1 else end
        changed, count = re.subn(pattern, replacement, source[start:end])
        result = source[:start] + changed + source[end:]
    else:
        result, count = re.subn(pattern, replacement, source)
    expected = {1, 2} if case_id == 'property-management' and variant == 1 else {1}
    if count not in expected:
        raise ValueError('冻结提交的业务接口与独立挑战不匹配。')
    path.write_text(result, encoding='utf-8', newline='\n')
