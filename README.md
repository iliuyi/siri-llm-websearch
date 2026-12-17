# Siri 大模型（联网搜索版）

> ✅ **已在 iOS Surge 上实测通过**（2026-12-17）
> 测试环境：iPhone · Surge（iOS）→ 自建 Anthropic 格式中转（Magpie）→ DeepSeek / codex 两路模型
> 实测项目：Siri 联网搜索 ✅ · Siri 画图（`generate_image`）✅ · 回复不再念出"我查一下……"开场白 ✅
> Loon / Stash / Quantumult X：**未测试**

本仓库基于 [baby (Yu9191) 的 siri-llm](https://github.com/githubdulong/Script/tree/master/BabyBackup/siri-llm)（MIT，v1.6.2），给 **中转（relay）+ Anthropic 格式** 加上了服务端联网搜索。其余功能（对话、写作工具、视觉智能、画图、设置面板）都和上游一样。

## 改了什么

只改了 `SiriLLM.request.js`，打了两个补丁（源码见 [`patch/apply_patch.py`](patch/apply_patch.py)）：

| 补丁 | 作用 |
| --- | --- |
| `anthropic-web-search` | `Provider=relay` 且 `RelayFormat=anthropic` 时，在请求的 `tools` 后面追加 `{type:"web_search_20250305",name:"web_search",max_uses:3}`，原有的 `generate_image` 保留 |
| `skip-search-preamble` | 解析 Anthropic 回复时，只取最后一个 `web_search_tool_result` 块之后的文字；后面没有文字就退回全文 |

另外 4 个脚本（`account` / `image` / `web` / `panel`）是上游原版，放在 `dist/` 里，方便模块一次装齐、版本一致。

## 安装（Surge）

1. 添加模块：
   ```
   https://raw.githubusercontent.com/iliuyi/siri-llm-websearch/main/Siri.LLM.sgmodule
   ```
2. 模块参数里填：
   - `Provider`：`relay`（已是默认）
   - `RelayURL`：你的中转地址，写到 `/v1`，例如 `https://your-relay.example.com/v1`
   - `RelayKey`：中转密钥（自建不需要可留空）
   - `RelayModel`：中转里的模型名
   - `RelayFormat`：`anthropic`（已是默认，**搜索只在这个格式下生效**）
   - 想画图：`ImageProvider=relay`、`ImageModel` 填中转里的画图模型
3. 开启 MITM 并信任证书（主机名模块已自动追加）。
4. **在 iPhone 上**重载 Surge 配置。

中转需要支持 Anthropic `/v1/messages`，并能执行服务端的 `web_search_20250305` 工具（官方 Anthropic API，或会把它转成下游模型搜索能力的中转）。

## 注意事项和坑

这些都是实际踩过的：

1. **设置面板会覆盖模块参数。** 脚本取参数是 `{...$argument, ...面板里保存的值}`。面板（iOS 设置 > 千问 > 反馈与申诉）里存过 `RelayFormat=openai`，你在模块参数或 conf 里改成 `anthropic` 也不生效，要去面板里改。
2. **别用自定义服务商的 Body 去加搜索工具。** Body 会最后合并，把 `tools` 整个替换掉，`generate_image` 跟着丢，画图就坏了。所以补丁是在脚本里"追加"工具。
3. **OpenAI 格式的 `web_search_options` 不可靠。** 直连 OpenAI 系模型能用，但经中转转给 DeepSeek 时，模型把搜索调用写成了正文里的文本，没人执行。换成 Anthropic 格式 + `web_search_20250305` 后正常。
4. **搜索前的开场白会被念出来。** 模型搜索前常先说一句"我查一下……"，不处理的话 Siri 会照念。这就是 `skip-search-preamble` 补丁的用途。
5. **模型需要知道今天几号。** 上游脚本会在系统提示末尾自动加当前日期；如果你绕过脚本直接测中转，记得自己带上日期，否则模型会猜一个错的日期，并拒绝搜"今天"的事。
6. **上游会在版本号不变时悄悄重新构建。** 1.6.2 就重建过，压缩后的变量名全变了。自动同步上游会把补丁冲掉；补丁按代码结构匹配、不认死变量名，可以用下面的方法重打。锚点对不上时脚本报错退出，不写文件。
7. **脚本跑在 iPhone 的 Surge 里。** 如果你家里还有网关上的 Surge，改那边没用，重载要在手机上做。
8. **有些问题不经过 Surge。** iPhone 本机判定为"网页搜索"的问题会直接走系统搜索，不会到脚本，这部分改不了。
9. **注意费用。** 按次计费的搜索每次都要钱；部分模型开搜索后，单次输入会涨到 2 万多 token。

## 上游更新后自己重打补丁

```bash
# 只给一个文件打补丁（可重复运行，已打过会提示 nothing to do）
python3 patch/apply_patch.py SiriLLM.request.js

# 或者从上游整套重建 dist/ 和模块
python3 tools/build_from_upstream.py
python3 -m unittest discover tests
```

只用 Python 3 标准库。

## 许可

- 上游 siri-llm：MIT，Copyright (c) 2026 baby (Yu9191)，原文见 [`upstream/LICENSE`](upstream/LICENSE)
- 打包的 `@nsnanocat/util`：Apache-2.0，见 [`upstream/NOTICE`](upstream/NOTICE) 和 [`upstream/licenses/`](upstream/licenses)
- 本仓库的补丁和工具脚本：MIT，见 [`LICENSE`](LICENSE)

本项目与上游作者、Apple、阿里千问无关。请遵守你所用模型服务和中转的使用条款。
