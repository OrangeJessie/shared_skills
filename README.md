# shared_skills

这里存放可复用的 skills。当前包含：

- `paper-reader`：读取学术论文、抓取论文 PDF，并生成可交付的独立 HTML 论文报告；也支持把报告切成竖版社媒尺寸截图。

## 安装或启用

把需要使用的 skill 目录复制或链接到本机的 skills 目录即可。推荐保留仓库里的 `paper-reader/` 目录作为唯一维护源，避免多份副本不一致。

如果你已经有同名目录，先确认不是旧版本再替换。启用后，开启一个新的会话，skill 会出现在可用 skills 列表里。

`paper-reader` 的论文检索脚本需要 Python 依赖。请在仓库根目录运行：

```bash
python3 -m pip install -r paper-reader/requirements.txt
```

生成竖版截图时会用到浏览器截图相关依赖；如果在普通终端里运行，需要先确保本地运行环境已安装对应依赖。

## 怎么调用

可以显式点名这个 skill：

```text
Use $paper-reader to read arXiv:1706.03762 and generate a standalone HTML report.
```

也可以自然语言触发，例如：

```text
帮我阅读 arXiv:1706.03762 并生成 HTML 报告。
```

```text
分析一下 Attention Is All You Need，重点讲方法机制和实验结果。
```

```text
帮我比较这几篇相关论文，输出一个多论文对比报告。
```

```text
我要把这个论文报告做成竖版社媒图，帮我生成截图。
```

## 支持的输入

- arXiv ID 或 arXiv URL
- 官方 PDF / technical report URL
- 论文标题或研究主题
- 代码仓库链接，尤其是说明文档里引用了论文的模型项目
- 多篇论文列表，用于横向对比
- 会议、年份、主题范围，例如“2025 年 RLHF 相关论文”

对于新论文、热点主题或时间敏感问题，助手会先在线核验来源，优先使用预印本平台、出版社、会议、作者主页、官方技术报告或项目主页。

## 输出内容

默认输出是一个独立 `.html` 文件，通常会保存到当前工作区的 `workspace/paper-reports/` 目录。报告会包含：

- TL;DR 和核心结论
- 论文元信息和来源链接
- 方法机制、公式解释、实现细节
- 实验结果、对比表、可复现性风险
- 必要时嵌入论文原始图表或截图
- 来源表和验证说明

如果你请求竖版社媒截图，输出会放在报告同目录下的截图目录中，默认尺寸为 `1080 x 1440`。

## 直接运行脚本

大多数时候让助手调用 skill 即可；需要手动调试时，可以进入 `paper-reader/` 目录运行脚本：

```bash
python3 scripts/search_arxiv.py "attention is all you need"
python3 scripts/fetch_paper_pdf.py 1706.03762
python3 scripts/report_builder.py --demo single --output paper_reader_demo.html
```

`SKILL.md` 是给助手读取的执行规范，普通使用者通常只需要按上面的提示词调用即可。
