"""
ODGE 2.0 BM25 词法检索引擎。

针对数据治理场景优化：
- 英文字段名称
- 下划线命名
- CamelCase
- 中文术语
- 专业缩写
- Unicode 归一化
- 中英文混合语义文档

BM25 负责词法候选召回，
不直接决定最终本体映射。
"""

import re
import unicodedata

from dataclasses import dataclass

import numpy as np

from rank_bm25 import BM25Okapi


def tokenize(
    text: str,
) -> list[str]:

    # 统一全角半角等 Unicode 表示。
    text = unicodedata.normalize(
        "NFKC",
        text,
    )

    # 拆分 PatientID、patientName 等命名。
    text = re.sub(
        r"([a-z0-9])([A-Z])",
        r"\1 \2",
        text,
    )

    text = text.casefold()

    tokens = []

    segments = re.findall(
        r"[a-z0-9]+|[\u3400-\u9fff]+",
        text,
    )

    for segment in segments:

        if re.fullmatch(
            r"[\u3400-\u9fff]+",
            segment,
        ):

            # 中文单字与二元词组。
            tokens.extend(
                list(segment)
            )

            tokens.extend(
                segment[index:index + 2]
                for index in range(
                    len(segment) - 1
                )
            )

        else:

            tokens.append(segment)

    return tokens


@dataclass(frozen=True)
class LexicalDocument:

    concept_id: str

    document: str


@dataclass(frozen=True)
class LexicalHit:

    concept_id: str

    document: str

    score: float

    rank: int


class BM25Retriever:

    def __init__(
        self,
        documents: list[LexicalDocument],
    ):

        ids = [
            item.concept_id
            for item in documents
        ]

        if len(set(ids)) != len(ids):
            raise ValueError(
                "Duplicate concept IDs"
            )

        self.documents = tuple(documents)

        self.corpus = [
            tokenize(item.document)
            for item in self.documents
        ]

        self.token_sets = [
            set(tokens)
            for tokens in self.corpus
        ]

        if (
            self.corpus
            and any(self.corpus)
        ):

            self.index = BM25Okapi(
                self.corpus,
                k1=1.5,
                b=0.75,
            )

        else:

            self.index = None

    def search(
        self,
        query: str,
        *,
        top_k: int = 50,
    ) -> list[LexicalHit]:

        if not 1 <= top_k <= 500:
            raise ValueError(
                "Invalid lexical top_k"
            )

        if self.index is None:
            return []

        tokens = tokenize(query)

        if not tokens:
            return []

        scores = self.index.get_scores(
            tokens
        )

        if not np.isfinite(scores).all():
            raise RuntimeError(
                "Invalid BM25 scores"
            )

        query_tokens = set(tokens)

        ranked = []

        for index, score in enumerate(scores):

            # 必须存在真实词法重叠。
            # 不因为排序需要而返回无关概念。
            if not (
                query_tokens
                & self.token_sets[index]
            ):
                continue

            ranked.append(
                (
                    index,
                    float(score),
                )
            )

        ranked.sort(
            key=lambda item: (
                -item[1],
                self.documents[
                    item[0]
                ].concept_id,
            )
        )

        return [
            LexicalHit(
                concept_id=(
                    self.documents[index].concept_id
                ),
                document=(
                    self.documents[index].document
                ),
                score=score,
                rank=rank + 1,
            )
            for rank, (
                index,
                score,
            ) in enumerate(ranked[:top_k])
        ]