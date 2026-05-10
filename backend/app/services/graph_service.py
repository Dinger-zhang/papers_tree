# app/services/graph_service.py
import logging
from neo4j import GraphDatabase
from app.config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

logger = logging.getLogger(__name__)

class Neo4jClient:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

    def close(self):
        self.driver.close()

    def add_paper_tree(self, paper_title: str, categories: dict, references: list):
        """
        将一篇论文的分类树写入 Neo4j。
        categories: 格式为 {"categories": [{"name":..., "description":..., "ref_ids":[...], "evidence":...}]}
        references: 列表，每个元素为 {"title":..., "first_author":..., "year":...}
        """
        with self.driver.session() as session:
            # 1. 创建论文节点
            result = session.run(
                "MERGE (p:Paper {title: $title}) ON CREATE SET p.created_at = datetime() RETURN id(p) AS paper_id",
                title=paper_title
            )
            paper_record = result.single()
            if not paper_record:
                raise RuntimeError("Failed to create Paper node")
            paper_id = paper_record["paper_id"]

            # 2. 创建 Cites 关系并记录顺序（同时创建 Reference 节点）
            for idx, ref_info in enumerate(references):
                ref_title = ref_info.get("title", "")
                ref_author = ref_info.get("first_author", "")
                ref_year = ref_info.get("year", 0)

                # 创建或合并文献节点
                session.run(
                    "MERGE (r:Reference {title: $title}) "
                    "ON CREATE SET r.first_author = $author, r.year = $year",
                    title=ref_title, author=ref_author, year=ref_year
                )
                # 论文 -> 引用关系，带顺序
                session.run(
                    "MATCH (p:Paper) WHERE id(p) = $pid "
                    "MATCH (r:Reference {title: $ref_title}) "
                    "MERGE (p)-[:CITES {order: $order}]->(r)",
                    pid=paper_id, ref_title=ref_title, order=idx
                )

            # 3. 遍历分类，创建分类节点，并建立 PAPER_HAS_CATEGORY 关系以及分类到引用的 INCLUDES 关系
            for cat in categories.get("categories", []):
                cat_name = cat["name"]
                cat_desc = cat.get("description", "")
                # 分类节点
                session.run(
                    "MERGE (c:Category {name: $name}) ON CREATE SET c.description = $desc",
                    name=cat_name, desc=cat_desc
                )
                # 论文 -> 分类
                session.run(
                    "MATCH (p:Paper) WHERE id(p) = $pid MATCH (c:Category {name: $name}) "
                    "MERGE (p)-[:HAS_CATEGORY]->(c)",
                    pid=paper_id, name=cat_name
                )

                # 处理该分类下的引用文献
                for ref_id in cat.get("ref_ids", []):
                    # ref_id 是整数，从 1 开始，对应 references 列表的索引 (ref_id-1)
                    if ref_id - 1 >= len(references):
                        logger.warning(f"Reference id {ref_id} out of range, skipped")
                        continue
                    ref_info = references[ref_id - 1]
                    ref_title = ref_info.get("title", "")
                    evidence = cat.get("evidence", "")
                    if ref_title:
                        session.run(
                            "MATCH (c:Category {name: $cat_name}) "
                            "MATCH (r:Reference {title: $ref_title}) "
                            "MERGE (c)-[:INCLUDES {evidence: $evidence}]->(r)",
                            cat_name=cat_name, ref_title=ref_title, evidence=evidence
                        )
            logger.info(f"Successfully wrote paper '{paper_title}' to Neo4j")

    def get_paper_tree(self, paper_title: str) -> dict:
        """
        根据论文标题从 Neo4j 中提取完整分类树，返回与原 API 兼容的字典。
        返回格式：
        {
            "paper_title": str,
            "references": [{"title": str, "first_author": str, "year": int}],
            "categories": {"categories": [...]}
        }
        """
        with self.driver.session() as session:
            # 1. 检查论文是否存在
            paper_result = session.run(
                "MATCH (p:Paper {title: $title}) RETURN p.title AS title",
                title=paper_title
            ).single()
            if not paper_result:
                raise ValueError(f"Paper '{paper_title}' not found in Neo4j")

            # 2. 获取引用的参考文献（按 CITES 关系的 order 排序）
            refs_result = session.run(
                "MATCH (p:Paper {title: $title})-[c:CITES]->(r:Reference) "
                "RETURN r.title AS title, r.first_author AS first_author, r.year AS year "
                "ORDER BY c.order",
                title=paper_title
            )
            references = []
            title_to_index = {}   # 映射文献标题 -> 在 references 列表中的索引（从 0 开始）
            for idx, record in enumerate(refs_result):
                ref_item = {
                    "title": record["title"],
                    "first_author": record["first_author"],
                    "year": record["year"]
                }
                references.append(ref_item)
                title_to_index[record["title"]] = idx

            # 3. 获取分类及每个分类下引用的文献
            categories_result = session.run(
                "MATCH (p:Paper {title: $title})-[:HAS_CATEGORY]->(c:Category) "
                "OPTIONAL MATCH (c)-[inc:INCLUDES]->(r:Reference) "
                "RETURN c.name AS cat_name, c.description AS cat_desc, inc.evidence AS evidence, "
                "       r.title AS ref_title "
                "ORDER BY c.name",
                title=paper_title
            )

            # 聚合分类数据
            cat_dict = {}
            for record in categories_result:
                cat_name = record["cat_name"]
                cat_desc = record["cat_desc"] or ""
                evidence = record["evidence"] or ""
                ref_title = record["ref_title"]

                if cat_name not in cat_dict:
                    cat_dict[cat_name] = {
                        "name": cat_name,
                        "description": cat_desc,
                        "ref_ids": [],
                        "evidence": ""
                    }
                # 处理证据：合并同一个分类下不同关系的 evidence
                if evidence:
                    if cat_dict[cat_name]["evidence"]:
                        # 如果已有证据且不同，用分号拼接
                        if evidence not in cat_dict[cat_name]["evidence"]:
                            cat_dict[cat_name]["evidence"] += "; " + evidence
                    else:
                        cat_dict[cat_name]["evidence"] = evidence

                if ref_title and ref_title in title_to_index:
                    ref_id = title_to_index[ref_title] + 1   # 前端 ref_ids 从1开始
                    if ref_id not in cat_dict[cat_name]["ref_ids"]:
                        cat_dict[cat_name]["ref_ids"].append(ref_id)

            # 确保 ref_ids 按数字顺序排序
            for cat in cat_dict.values():
                cat["ref_ids"].sort()

            categories = {"categories": list(cat_dict.values())}

            return {
                "paper_title": paper_title,
                "references": references,
                "categories": categories
            }

# 单例客户端
neo4j_client = Neo4jClient()