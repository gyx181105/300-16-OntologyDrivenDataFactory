
"""
ODGE 字段上下文图谱邻域提取器。

设计目标：
1. 从已有 FCG 提取有界的一阶邻域。
2. 保留结构关系及其证据权重。
3. 不向模型发送任何原始数据值。
4. 避免对每个字段重复扫描整个图。

注意：
FCG 中的 adjacent 只代表字段排列相邻，
不代表两个字段存在确定的业务关联。
"""

from collections import defaultdict

from pydantic import BaseModel, ConfigDict, Field


class NeighborEvidence(BaseModel):
    """单个邻居字段的结构证据。"""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    ordinal: int
    field_name: str
    physical_type: str
    initial_semantic: str

    relation: str

    weight: float = Field(
        ge=0,
        le=1,
    )


class NeighborhoodIndex:
    """
    FCG 邻域索引。

    初始化时一次性构建邻接表，
    避免宽表场景出现 O(N²) 的全图扫描。
    """

    def __init__(
        self,
        graph,
        semantic_results,
    ):

        self.nodes = {
            node.ordinal: node
            for node in graph.nodes
        }

        self.semantic_results = semantic_results

        self.adjacency = defaultdict(list)

        for edge in graph.edges:

            # 当前只接受已定义的结构关系。
            if edge.relation not in {
                "adjacent",
                "same_normalized_name",
            }:
                continue

            if edge.source == edge.target:
                continue

            # 双向索引不意味着业务关系双向成立，
            # 这里只用于上下文检索。
            self.adjacency[edge.source].append(
                (
                    edge.target,
                    edge.relation,
                    edge.weight,
                )
            )

            self.adjacency[edge.target].append(
                (
                    edge.source,
                    edge.relation,
                    edge.weight,
                )
            )

        # 预先排序，保证结果稳定。
        for edges in self.adjacency.values():

            edges.sort(
                key=lambda item: (
                    -item[2],
                    item[0],
                    item[1],
                )
            )

    def neighbors(
        self,
        ordinal: int,
        *,
        limit: int = 6,
    ) -> list[NeighborEvidence]:
        """返回目标字段的一阶邻域证据。"""

        if not 0 <= limit <= 16:
            raise ValueError(
                "Invalid neighborhood limit"
            )

        if limit == 0:
            return []

        output = []
        seen = set()

        for target, relation, weight in (
            self.adjacency.get(ordinal, [])
        ):

            if target in seen:
                continue

            node = self.nodes.get(target)

            if node is None:
                continue

            semantic = (
                self.semantic_results.get(target)
            )

            output.append(
                NeighborEvidence(
                    ordinal=target,

                    field_name=node.name[:128],

                    physical_type=str(
                        node.physical_type
                    ),

                    initial_semantic=(
                        str(semantic.kind)
                        if semantic is not None
                        else "unknown"
                    ),

                    relation=relation,
                    weight=weight,
                )
            )

            seen.add(target)

            if len(output) >= limit:
                break

        return output
