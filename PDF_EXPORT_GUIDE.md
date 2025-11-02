# 📄 xQuantify Trading Analyzer - PDF 导出指南

## 🎯 关于 PDF 导出功能

Trading Analyzer 现在支持自动生成 PDF 版本报告，方便您保存、打印或分享分析结果。

---

## 📦 安装方法

### 方案1：WeasyPrint（推荐，纯 Python）

WeasyPrint 是纯 Python 实现，安装简单，跨平台兼容性好。

```bash
pip install weasyprint
```

**优点：**
- ✅ 纯 Python，无需额外系统依赖
- ✅ 跨平台兼容（Windows/Mac/Linux）
- ✅ 安装简单
- ✅ 支持完整的 CSS3 样式

**注意事项：**
- 首次使用时可能需要下载字体渲染库（自动完成）
- Windows 用户如遇到问题，可能需要安装 [GTK3 运行时](https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases)

### 方案2：PDFKit（需要额外安装）

PDFKit 基于 wkhtmltopdf，渲染效果更接近浏览器。

#### Step 1: 安装 Python 包
```bash
pip install pdfkit
```

#### Step 2: 安装 wkhtmltopdf

**Windows:**
1. 下载：https://wkhtmltopdf.org/downloads.html
2. 安装到默认路径：`C:\Program Files\wkhtmltopdf\`
3. 重启命令行窗口

**MacOS:**
```bash
brew install wkhtmltopdf
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install wkhtmltopdf
```

---

## 🚀 使用方法

### 自动生成PDF（推荐）

默认配置已启用 PDF 导出，运行分析器即可：

```bash
python TradingAnalyzer.py
```

程序会自动生成两个文件：
- `xquantify_trading_analysis_report.html` - HTML 版本（可在浏览器查看）
- `xquantify_trading_analysis_report.pdf` - PDF 版本（可打印/分享）

### 禁用PDF导出

如果不需要 PDF，可在配置中关闭：

```python
ANALYSIS_CONFIG = {
    ...
    "OUTPUT_PDF": False,  # 设为 False 禁用 PDF 导出
    ...
}
```

---

## 🛠️ 故障排查

### 问题1: "未安装 PDF 导出库"

**症状：**
```
⚠️ PDF导出需要安装以下库之一:
   方案1: pip install pdfkit (还需安装 wkhtmltopdf)
   方案2: pip install weasyprint (推荐，纯Python)
```

**解决方法：**
按照上面的[安装方法](#安装方法)安装任一库即可。

### 问题2: WeasyPrint 字体问题

**症状：**
PDF 中文字显示异常或缺失

**解决方法（Windows）：**
```bash
# 安装 GTK3 运行时
# 下载地址：https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases
```

**解决方法（Linux）：**
```bash
sudo apt-get install fonts-noto-cjk  # 安装中文字体
```

### 问题3: PDFKit 找不到 wkhtmltopdf

**症状：**
```
⚠️ pdfkit转换失败: No wkhtmltopdf executable found
```

**解决方法：**
1. 确认已安装 wkhtmltopdf
2. 检查环境变量 PATH 中是否包含 wkhtmltopdf 安装路径
3. 或在代码中指定路径：

```python
# 如果需要手动指定 wkhtmltopdf 路径（不推荐，影响可移植性）
config = pdfkit.configuration(wkhtmltopdf='C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe')
pdfkit.from_file(html_file, pdf_file, configuration=config)
```

---

## 💡 高级用法

### 仅生成 PDF（不保存 HTML）

如果只需要 PDF 版本，修改配置：

```python
ANALYSIS_CONFIG = {
    ...
    "OUTPUT_HTML": False,  # 不保存 HTML 文件
    "OUTPUT_PDF": True,    # 仅生成 PDF
    ...
}
```

### 自定义输出文件名

```python
ANALYSIS_CONFIG = {
    ...
    "OUTPUT_FILE": "my_custom_report.html",  # PDF 会自动命名为 my_custom_report.pdf
    ...
}
```

### 批量生成多个周期的报告

```python
periods = [30, 60, 90, 180]

for days in periods:
    config = ANALYSIS_CONFIG.copy()
    config['ANALYSIS_DAYS'] = days
    config['OUTPUT_FILE'] = f'report_{days}days.html'

    analyzer = TradingAnalyzer(config)
    analyzer.run_full_analysis()

# 生成：
# report_30days.html + report_30days.pdf
# report_60days.html + report_60days.pdf
# report_90days.html + report_90days.pdf
# report_180days.html + report_180days.pdf
```

---

## 🌐 浏览器打印 PDF（备用方案）

如果无法安装 PDF 导出库，可以使用浏览器打印功能：

1. 用浏览器打开生成的 HTML 报告
2. 按 `Ctrl+P` (Windows) 或 `Cmd+P` (Mac)
3. 选择"打印到 PDF"或"另存为 PDF"
4. 调整设置：
   - 纸张大小：A4
   - 边距：默认
   - 背景图形：开启（保留报告样式）
5. 保存

---

## 📊 PDF 质量优化建议

### 1. 报告内容优化
- 分析周期不宜过长（建议 90-180 天），避免数据过多导致文件过大
- 品种数量过多时，可设置过滤条件

### 2. 样式优化
- 暗色主题在屏幕上效果最佳
- 打印时浏览器会自动调整为打印友好模式

### 3. 文件大小控制
- HTML 报告通常 < 1MB
- PDF 报告通常 < 5MB
- 如果包含大量图表数据，可能更大

---

## 📞 技术支持

如有其他问题，请查阅：
- [xQuantify 官网](https://xquantify.com)
- [项目文档](./TRADING_ANALYZER_README.md)

---

## ✅ 推荐配置

```python
ANALYSIS_CONFIG = {
    "MT5_LOGIN": YOUR_LOGIN,
    "MT5_PASSWORD": "YOUR_PASSWORD",
    "MT5_SERVER": "YOUR_SERVER",
    "ANALYSIS_DAYS": 90,
    "OUTPUT_HTML": True,   # ✅ 生成 HTML（浏览器查看）
    "OUTPUT_PDF": True,    # ✅ 生成 PDF（打印/分享）
    "OUTPUT_FILE": "xquantify_trading_analysis_report.html"
}
```

安装推荐：
```bash
pip install weasyprint  # 简单可靠
```

---

**xQuantify Trading Analyzer** - 让数据驱动您的交易决策 📈

© 2025 xQuantify. All Rights Reserved.
