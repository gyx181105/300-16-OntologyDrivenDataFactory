"""Conservative identifier token normalization; no domain-specific test aliases."""
import re
import unicodedata

TOKEN_EQUIVALENTS = {"pat":"patient","no":"id","number":"id","num":"id","val":"value","qty":"quantity"}

def field_tokens(name: str) -> tuple[str,...]:
    name = unicodedata.normalize("NFKC",name)
    name = re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",name)
    name = re.sub(r"([A-Z])([A-Z][a-z])",r"\1 \2",name)
    return tuple(TOKEN_EQUIVALENTS.get(t,t) for t in re.findall(r"[^\W_]+",name.casefold()))

def token_key(name: str) -> tuple[str,...]:
    return field_tokens(name)
