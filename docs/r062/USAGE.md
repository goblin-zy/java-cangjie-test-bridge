# R06.2 候选：静态材料与查询

工具输入 Java 源码、真实环境和片段范围，输出两层材料。它不调用模型，不生成目标语言，也不执行输入项目测试。

需要 JDK 17、Python 及既有工具依赖。运行 `python -m r06 --help`。原 generate、query、verify、package 和配置格式继续有效，详见 ../r061/USAGE.md。r06.1 是兼容的材料格式名称，当前生产投影包含 R06.2 阅读改进。

在源码包根目录安装声明的 Python 依赖后再执行验证：

```powershell
python -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
```

requirements 固定 jsonschema 4.25.1 和 tiktoken 0.12.0。源码包不包含当前机器的 .deps 环境。离线机器需要预先准备相同平台的依赖；本轮解压复验使用独立复制的本机已安装依赖，未从原工作树导入生产模块。首次未安装依赖的失败及 PyPI 超时日志均保留。

第一层保留完整当前片段，支撑声明、保留原因、额外语义、未知和直接查询。第二层保留原始源码、规范事实及证据。context-index.json 是程序路由数据，Agent 不需默认阅读。

解压 context.zip 后进入解压目录。按 primary 中的 PowerShell 命令设置 `$task`，随后执行指定 `read` 查询。源码包所在目录需在 Python 的模块搜索路径，例如在 PowerShell 设置 `$env:PYTHONPATH='源码包解压目录'`。如果 python 不在 PATH，用实际 Python 可执行文件替换命令中的 python。

```powershell
$task = 'primary/fragments/实际文件名.md'
python -m r06 read --output . --primary $task --lookup contract
python -m r06 read --output . --primary $task --lookup event:1
python -m r06 read --output . --primary $task --lookup value:1
python -m r06 read --output . --primary $task --lookup gap:1
```

以上文件名是语法示例，真实任务文件名和成员查询已写在每份 primary 中。编号从 1 开始，按当前包注册资源排序；不同包间不要缓存编号。支持 gap、event、value、origin、evidence、business；不存在的编号明确报错。`source:完整声明签名` 精确查询成员，不做同名猜测；`source-file` 获取完整当前测试文件。完整契约可能较大，超限时明确报错，需要时显式 `--max-bytes 64000000`，不静默截断。

若正文标记 MUST QUERY，执行当前任务展示的 `--lookup required --max-bytes 64000000`，一次获取全部登记的必读资源。此入口同样检查每条资源的任务范围和哈希，不需要打开 context-index.json。仅取第一条 gap 详情不能替代必读材料。

原 query 支持稳定资源 ID、kind、fragment 和 snapshot，用于跨调用审计和拒绝过期身份。查询仅依赖交付包；独立 verify 和重建材料需要对应冻结编译索引。机器字段保留在查询响应及索引，不属于默认阅读正文。

支撑源码保留理由不表示代码已经执行。类初始化、实例初始化、fixture 和延迟回调均不被描述为确定的运行结果。无法证明安全延后的代码继续提供全文。

本轮修复文件管理器的物理身份适配和真实 SOURCE_PATH。jmustache 主源码归因恢复，但测试源与命名模块的可读性存在真实诊断，不能将候选版本称为三个项目语义全面就绪。不要自动添加 --add-reads、删除 module-info.java 或修改可信门槛来消除错误。
