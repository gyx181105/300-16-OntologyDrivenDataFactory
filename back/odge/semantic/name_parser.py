"""保守组合解析：完整词元匹配，不使用任意子串或未知修饰词。"""
import re
import unicodedata
from .type_system import SemanticType as T

PARSER_VERSION = "1.0.0"
_TOKEN_ALIASES = {"pat":"patient","adm":"admission","dt":"date",
                  "val":"value","qty":"quantity"}
# 有序组合，未知词元不丢弃，避免 previous/flag/unit 等修饰语误判。
_RULES = {
    ("patient","admission","date"): T.ADMISSION_TIME,
    ("patient","admission","time"): T.ADMISSION_TIME,
    ("admission","date"): T.ADMISSION_TIME,
    ("admission","time"): T.ADMISSION_TIME,
    ("patient","birth","date"): T.BIRTH_DATE,
    ("person","birth","date"): T.BIRTH_DATE,
    ("patient","id"): T.PERSON_IDENTIFIER,
    ("person","id"): T.PERSON_IDENTIFIER,
    ("lab","result","value"): T.LAB_MEASUREMENT,
    ("order","quantity"): T.QUANTITY,
    ("order","amount"): T.AMOUNT,
    ("transaction","amount"): T.AMOUNT,
}

def tokenize(name: str) -> tuple[str,...]:
    name=unicodedata.normalize("NFKC",name)
    name=re.sub(r"([A-Z])([A-Z][a-z])",r"\1 \2",name)
    name=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",name)
    return tuple(re.findall(r"[^\W_]+",name.casefold()))

def composed_type(name: str) -> T | None:
    tokens=tokenize(name)
    if not 2<=len(tokens)<=6:
        return None
    return _RULES.get(tuple(_TOKEN_ALIASES.get(t,t) for t in tokens))
