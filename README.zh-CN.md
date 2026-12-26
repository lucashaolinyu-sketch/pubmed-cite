<div align="center">

# pubmed-cite

**零依赖 PubMed 文献检索与标准引用导出工具 —— CLI + Python 库 + 内置 MCP Server**

[English README](./README.md) · [MIT 协议](./LICENSE)

</div>

---

> 由 AI 编程工具构建，源于我自己的学习需求。

直接调用 NCBI PubMed 官方 E-utilities XML 接口，**零幻觉、零第三方运行时依赖**，一键导出 **8 种标准引用格式**：

`APA 7` · `Harvard` · `Vancouver` · `Nature` · `BibTeX` · `RIS` · `Markdown` · `JSON`

- **写论文/实验报告刚需**：支持只搜综述 (`--review`)、PMC 开放获取 (`--open-access`)、按年份筛选 (`--since`)、DOI 去重。
- **内置零依赖 MCP Server**：直接接入 Claude Desktop / Cursor / Antigravity，让 AI 检索真实文献并输出可靠引用。
- **严格校验**：所有作者、卷期页码、DOI、PMID 均来自 PubMed 官方 XML，不编造字段。

## 安装

```bash
pip install -e .
```

可选环境变量（申请免费 `NCBI_API_KEY` 后限速从 3 req/s 提升至 10 req/s）：

```bash
export NCBI_API_KEY="your-free-ncbi-key"
export NCBI_EMAIL="you@example.com"
```

## 命令行快速上手

```bash
# 检索 2024 年以后的综述，同时导出 APA 7 与 BibTeX 文件
pubmed-cite "CRISPR sickle cell" --review --since 2024 -n 5 -f apa,bib -o refs

# 按 PMID 导出英国/爱尔兰高校常用 Harvard 格式
pubmed-cite --pmid 38123456,37654321 -f harvard

# 按 DOI 导出 Obsidian/Notion 文献阅读卡片
pubmed-cite --doi 10.1038/s41586-024-00001-x -f markdown

# 检索开放获取最新文献并导出 Vancouver 编号引用
pubmed-cite "glycolysis regulation" --open-access --sort newest -n 10 -f vancouver
```

## MCP Server 配置

```json
{
  "mcpServers": {
    "pubmed-cite": {
      "command": "pubmed-cite-mcp"
    }
  }
}
```

## 运行离线测试

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 许可证

[MIT](./LICENSE)
