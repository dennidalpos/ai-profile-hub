import importlib.util
from pathlib import Path

from profile_switch.launch import GATEWAY_OVERRIDES

SPEC = importlib.util.spec_from_file_location(
    'smoke_package', Path(__file__).resolve().parent.parent / 'scripts' / 'smoke_package.py')
smoke_package = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke_package)


def test_package_environment_removes_inherited_gateway_and_runtime_overrides():
    gateway = {name for names in GATEWAY_OVERRIDES.values() for name in names}
    assert {'ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_VERTEX', 'OPENAI_BASE_URL',
            'GOOGLE_GEMINI_BASE_URL'} <= gateway
    base = {name: 'inherited' for name in gateway} | {'PYTHONPATH': 'dev', 'SystemRoot': 'C:/Windows',
                                                       'KEEP_ME': '1'}
    env, removed = smoke_package.package_environment(base)
    assert not gateway & env.keys()
    assert 'PYTHONPATH' not in env and env['KEEP_ME'] == '1'
    assert set(removed) == gateway | {'PYTHONPATH'}
    assert base['ANTHROPIC_BASE_URL'] == 'inherited'  # the caller's environment is not changed


def test_package_environment_reports_nothing_when_no_override_is_inherited():
    env, removed = smoke_package.package_environment({'SystemRoot': 'C:/Windows'})
    assert removed == [] and 'PATH' in env
