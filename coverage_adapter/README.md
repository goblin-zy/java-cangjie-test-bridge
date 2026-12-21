# 可选覆盖率证据

只读取运行清单、JaCoCo XML、cjcov JSON 和可选的 LLVM gcov 报告，将动态记录关联到已有静态声明。模块不调用模型、编译器或测试，不改变静态选择、断言来源判断和两层架构。总控采集器为单独入口，默认关闭。

详细说明见 [双端覆盖率使用说明](../docs/coverage/使用说明.md)，结果见 [开发评估](../docs/coverage/开发评估报告.md)。生产模块使用 Python 标准库；JSON Schema 校验测试可安装 requirements-test.txt。

```powershell
python -m coverage_adapter ingest --run D:/runs/java/run.json --static D:/context/java --out D:/evidence/java
python -m coverage_adapter read --bundle D:/evidence/java --run-id RUN --test-id '包.类#测试' --member '包.业务类#方法(描述符)返回值' --view details
python -m orchestrator.coverage_evidence --config config.json --output D:/new-run
python -m orchestrator.coverage_evidence --config config.json --output D:/new-run --enabled
```

第三条命令只返回 DISABLED，不读取配置、不探测工具、不创建目录。ingest 是显式导入，不启动采集。导入/采集不可用返回 2，静态材料仍可独立使用。

运行清单是外部采集者提供的身份与构建证据，不是数字签名或防恶意伪造机制。报告本身不能独立证明测试身份；模块核对清单、静态包、日志、源码、报告和构建文件。缺失或冲突会降级，不解释为零覆盖。历史回放应标 ARCHIVE，合成夹具标 SYNTHETIC，二者只产生 PARTIAL。
