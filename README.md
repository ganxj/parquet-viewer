# Parquet Viewer

一个基于 FastAPI 和 PyArrow 的轻量级 Web 工具，用于在浏览器中上传、查看、编辑、删除并重新导出 `.parquet` 文件。

## 项目简介

这个项目的目标很直接：把原本需要写脚本处理的 parquet 文件操作，变成一个可以直接在浏览器里完成的可视化流程。

适合以下场景：

- 快速查看 parquet 文件中的全部字段和数据内容
- 对少量或中等规模数据做临时修正
- 删除错误行或补充少量新数据
- 将修改结果重新导出为新的 parquet 文件

## 功能特性

- 上传本地 `.parquet` 文件
- 自动解析并展示全部字段
- 支持直接编辑表格中的单元格
- 支持删除任意行
- 支持新增空行
- 支持将修改后的数据重新导出为 parquet 文件
- 对常见字段类型提供基础转换支持
- 对复杂嵌套字段以 JSON 文本形式展示和编辑

## 技术栈

- 后端：FastAPI
- 前端：HTML / CSS / JavaScript
- 表格组件：Tabulator
- parquet 读写：PyArrow

## 项目结构

```text
parquet-viewer/
├─ app/
│  ├─ main.py              # FastAPI 入口与上传/导出接口
│  ├─ templates/
│  │  └─ index.html        # 页面模板
│  └─ static/
│     ├─ app.js            # 前端交互逻辑
│     └─ styles.css        # 页面样式
├─ requirements.txt
└─ README.md
```

## 环境要求

- Python 3.11
- 建议使用 Conda 虚拟环境

## 快速开始

如果你本地已经有 `py3_11` 环境，可以直接使用：

```bash
conda activate py3_11
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

启动后访问：

```text
http://127.0.0.1:8000
```

## 使用方式

1. 打开网页。
2. 选择本地 parquet 文件。
3. 点击“读取文件”。
4. 在表格中直接修改单元格内容，或删除不需要的行。
5. 如有需要，可以新增空行并补充数据。
6. 设置导出文件名。
7. 点击“导出 parquet”下载新的文件。

## 数据类型说明

- `integer`：按整数处理
- `float`：按浮点数处理
- `boolean`：支持 `true/false`、`1/0`、`yes/no`
- `date`：建议使用 `YYYY-MM-DD`
- `datetime`：建议使用 ISO 8601 格式
- `time`：建议使用 `HH:MM:SS`
- `json`：列表、结构体等复杂字段会转换为 JSON 文本编辑
- `binary`：以 base64 字符串形式处理

## 已验证内容

已在本地 `Python 3.11` 环境中完成以下验证：

- 首页可正常打开
- parquet 文件可正常上传和解析
- 表格编辑后可正常导出新 parquet 文件
- 导出文件可再次被 PyArrow 正常读取

## 适用范围与限制

- 这是一个轻量级本地管理工具，更适合中小规模 parquet 文件
- 超大文件在浏览器内展示时会受到内存和渲染性能限制
- 当前版本更适合人工修正数据，不适合复杂批量清洗任务

## 后续可扩展方向

- 按列筛选和全文搜索
- 数据排序
- 保留更完整的原始 schema 信息
- 增加批量编辑能力
- 增加自动化测试

## License

如果你准备开源发布，建议补充一个明确的开源许可证，例如 `MIT`。
