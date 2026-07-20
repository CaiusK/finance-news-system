# 财经新闻雷达 Financial News Radar

一个从零搭建的财经新闻智能分析系统，覆盖数据采集、存储、处理（NLP）、应用（RAG+Agent）

完整四层流水线。项目定位：验证"数据产品全生命周期设计"能力的实操练习，非生产级产品。

## 项目背景

针对"高级数据方案经理"岗位面试准备而搭建，目标是把"数据产品全生命周期处理流程"这套

方法论真正跑通、理解透彻，而不是停留在背概念层面。技术选型遵循"用最简单的工具，跑通

完整的架构思路"，并在每一层技术选型上明确标注其企业级对应方案。

## 系统架构

四层流水线，从新闻抓取到智能问答：

采集层 → 存储层 → 处理层 → 应用层（RAG + Agent）→ API接口层 → 前端展示层

## 技术选型与企业级对应

| 层级 | 本项目方案 | 企业级对应 | 核心区别 |

|---|---|---|---|

| 采集 | AKShare API + 定时脚本 | Scrapy集群 / Kafka削峰 / Airflow编排 | 规模化调度与容错能力 |

| 存储-原始层 | 本地文件 | HDFS数据湖 | 分布式容错、海量吞吐 |

| 存储-结构化层 | SQLite | MySQL / HBase | 并发写入能力（本项目实测遇到过SQLite并发锁定问题） |

| 处理-清洗分词 | jieba + 正则 | Spark分布式ETL | 数据规模到TB级才需要真正分布式 |

| 处理-情感分析 | 规则词典法 + LLM API | 私有化部署模型集群批量推理 | 见 docs/phase2_sentiment_analysis.md 的方法论对比 |

| 应用-向量化 | bge-small-zh（本地推理） | 企业级embedding服务集群 | 推理吞吐量级不同 |

| 应用-向量库 | Chroma（本地持久化） | Milvus / Pinecone集群 | 分布式检索能力、多租户支持 |

| 应用-生成 | OpenAI API (gpt-5.6-luna) | 同款API或私有化部署 | 部署形态不同，逻辑一致 |

| API接口 | FastAPI | 同款，生产环境加网关/鉴权/限流 | 见架构演进路径 |

| 前端展示 | Streamlit | Vue/React + 独立后端服务 | 快速demo vs 生产级前端 |

## 项目结构

finance-news-system/
├── collector/ # 采集层：数据源验证、正式采集脚本
├── storage/ # 存储层：SQLite表结构与连接管理
├── processing/ # 处理层：清洗、实体识别、双方法情感分析
├── app/ # 应用层：RAG检索生成、Agent路由、SQL工具、API、前端
├── docs/ # 各阶段的分析发现与产品文档
├── data/ # 运行时数据（不进版本控制）
└── requirements.txt

## 快速开始

```bash

# 1. 创建虚拟环境

python3 -m venv .venv

source .venv/bin/activate

pip install -r requirements.txt

# 2. 配置环境变量（复制模板后填入真实key）

cp .env.example .env

# 编辑 .env，填入 OPENAI_API_KEY

# 3. 依次跑通四层流水线

python collector/collect_news.py          # 采集

python -m processing.pipeline               # 处理（清洗/NER/情感分析）

python -m app.embed_index                    # 建立RAG向量索引

# 4. 启动服务（需要两个终端）

uvicorn app.api:app --reload                 # 后端API

streamlit run app/streamlit_app.py          # 前端界面

```

## 核心设计判断

- **数据源合规评估**：财新网数据源因付费墙风险被主动排除，详见 `collector/verify_data_sources.py` 中的决策注释

- **SQL注入防护**：Agent的SQL工具坚持参数化查询模板，LLM只负责抽取参数、不生成SQL语句本身

- **规则法 vs LLM法情感分析对比**：19%一致率，三种不一致模式的归因分析，见 `docs/phase2_sentiment_analysis.md`

- **RAG检索质量观察**：生成层对检索噪声的自然容错、检索结果多样性不足问题，见 `docs/phase3_rag_findings.md`

- **Agent路由的模板覆盖边界**：见 `docs/phase4_agent_findings.md`

## 已知限制

- 语料库规模小（当前16条已索引新闻），检索效果的可扩展性未经大规模验证

- SQL工具模板覆盖有限，长尾查询意图无法回答（见 docs/phase4_agent_findings.md）

- 检索结果缺少多样性重排（MMR等），高度相似的重复报道会挤占Top-K

- 当前为单体架构（modular monolith），微服务演进路径见 docs/microservices_evolution.md（待补充）
