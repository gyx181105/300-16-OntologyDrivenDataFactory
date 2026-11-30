
"""
ODGE V5.2 上下文增强本体映射适配器。

本模块只增加算法版本标记和上下文证据追踪。

不降低已有映射阈值。
不改变 V5.1 的硬约束。
不自动批准任何模型生成的映射。
"""

from odge.ontology.alignment_v51 import (
    OntologyAlignerV51,
)

from odge.sir.validator import validate_sir


class OntologyAlignerV52(
    OntologyAlignerV51
):

    def __init__(
        self,
        snapshot,
        predictions=None,
        *,
        documents,
        baseline=None,
    ):

        super().__init__(
            snapshot,

            predictions,

            baseline=baseline,
        )

        self.documents = {
            doc.field_id: doc
            for doc in documents
        }

        if len(self.documents) != len(documents):

            raise ValueError(
                "Duplicate context document IDs"
            )

    def align(
        self,
        field,
        semantic,
        **scope,
    ):

        field_id = scope["field_id"]

        document = self.documents.get(
            field_id
        )

        # 确认上下文文档与目标字段一致。
        if document is not None:

            if (
                document.field_name
                != field.name[:256]

                or document.physical_type
                != str(field.inferred_type)
            ):

                raise ValueError(
                    "Context document mismatch"
                )

        result = super().align(
            field,
            semantic,
            **scope,
        )

        trace = self.decision_trace[
            field_id
        ]

        trace["context_used"] = (
            document is not None

            and field_id in self.predictions
        )

        if document is not None:

            # 只记录经过白名单构造的上下文，
            # 不保存原始数据值。
            trace["context_evidence"] = {

                "table_name":
                    document.table.table_name,

                "profile_available":
                    document.profile.available,

                "neighbor_count":
                    len(document.neighbors),

                "document_version":
                    document.document_version,
            }

        if trace["decision_reason"] in {
            "model_ontology_proposed",
            "semantic_only_accepted",
        }:

            provenance = (
                result.provenance.model_copy(
                    update={
                        "algorithm_version":
                            "alignment-0.5.2-context"
                    }
                )
            )

            result = result.model_copy(
                update={
                    "provenance": provenance,
                    "review_required": True,
                }
            )

        validate_sir(
            result,
            self.snapshot,
        )

        return result
