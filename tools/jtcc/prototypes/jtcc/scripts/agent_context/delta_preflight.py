"""Explicit full-verification dependency precheck; no unofficial counting fallback."""
import importlib.metadata
import jtcc as core
from agent_context.expression_facts import hashfile


def preflight():
    versions={}
    for name in ['jsonschema','tiktoken']:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError as error:raise ValueError('DELTA_DEPENDENCY_MISSING: '+name+'; install prototypes/jtcc/requirements.txt; FULL_VALIDATION_NOT_PERFORMED') from error
    if versions['tiktoken']!='0.12.0':raise ValueError('DELTA_TOKENIZER_VERSION_UNSUPPORTED: '+versions['tiktoken'])
    path=core.HOME/'vendor/tokenizer/cl100k_base.tiktoken'
    expected='223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7'
    if not path.is_file() or hashfile(path)!=expected:raise ValueError('DELTA_TOKENIZER_VOCABULARY_MISSING_OR_CHANGED')
    try:core.tokens('JTCC semantic delta')
    except ImportError as error:raise ValueError('DELTA_NATIVE_TOKENIZER_DEPENDENCY_UNAVAILABLE; FULL_VALIDATION_NOT_PERFORMED') from error
    return {'status':'READY_FOR_FULL_STATIC_VALIDATION','packages':versions,'tokenizer':'cl100k_base','vocabularySha256':expected,'unofficialCounterUsed':False}
