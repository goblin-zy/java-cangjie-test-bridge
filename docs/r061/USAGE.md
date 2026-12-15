# R06.1 独立静态上下文工具

继承R06已实现入口和D0–D7底座。输入Java工程及固定环境，或已冻结compiler索引；输出当前完整片段、必要支撑源码、额外静态语义及按任务查询的完整事实。CLI默认R06.1；`--format r06`保留旧生成格式。旧Python `generate`保留兼容，新接口为`r06.consumer61.generate61`。没有模型、C03、目标骨架、Batch或译文处理。

## 环境与生成

使用完整JDK17和固定Python；依赖安装到工具隔离目录：

```powershell
$PY = '<Python实际路径>'
$env:JAVA_HOME = '<完整JDK17路径>'
$env:PATH = "$env:JAVA_HOME/bin;$env:PATH"
& $PY -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
& $PY -m r06 generate --config request.json
```

```json
{
  "project": "../example/java",
  "output": "../runs/demo",
  "files": ["src/test/java/demo/ExampleTest.java"],
  "environment": {"javaHome": "D:/env/jdk-17"},
  "analysis": {"mode": "STATIC_ONLY", "release": 8, "source_encoding": "UTF-8", "classpath": ["D:/libs/junit-4.11.jar", "D:/libs/hamcrest-core-1.3.jar"]},
  "context": {"max_depth": 8, "max_nodes": 128}
}
```

`project`可替换为`index`以复用冻结索引，二者互斥。实际同索引验收使用`generate --index ... --file ... --output ...`；Levenshtein另接原`--external members.json`。配置路径相对配置文件，environmentProfile内路径相对环境文件。工程JAR与分析器的JavaParser/JSS JAR分开。JDK与项目release分开。源码严格解码，不改源来配合分析；现有Commons Text样本明确使用ISO-8859-1。

## 独立查询

从当前片段的`context-index.json`条目读取`lookup`，不要求Agent默认阅读全索引。索引由消费程序定位当前任务；第一层已经是一份独立可读材料。

```powershell
& $PY -m r06 query --output D:/runs/demo --resource 'contract:<fragmentId>' --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource '<sourceAnchorRef>' --kind evidence --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource '<eventId>' --kind event --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource '<valueId>' --kind value --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource '<valueId>' --kind origin --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource '<methodSymbol>' --kind business --fragment '<fragmentId>'
& $PY -m r06 query --output D:/runs/demo --resource 'S<symbolId>' --kind source_member --fragment '<fragmentId>'
```

`task:<fragmentId>`返回候选、选择证明、统一缺口、初始化关系和源码资源引用；`gap:<fragmentId>:<gapId>`返回单条缺口。未显式提供kind且同一ID同时表示value/origin等时明确拒绝歧义。`--fragment`检查任务作用域；`--snapshot`检查预期快照。未知资源、错任务、过期、损坏内容、越界和缺失指针拒绝。默认响应上限2,000,000字节，超过上限不截断；可明确设置`--max-bytes`取完整大契约。

片段契约返回本任务的tests、assertions、originTests、unsupported/discovery、businessApplications，以及可达event/value/symbol/reference/evidence/origin/business/binding/syntax事实。原始ID和条件保留。完整审计快照中的`document`是旧阶段的来源标签，不是要求消费者打开的本包相对文件；按资源ID或已返回事实读取。region/effect等事实保留在当前测试结构内，不必再取整文件。一般语法节点的补充只提供已引用的种类和源锚点，不冒充完整新AST分析。

完整原源码只保存一次，成员按原始字节区间提取；任务文件不再重复内嵌源码。规范D2–D5审计事实保留一份；细粒度资源是指针，查询可在独立解压的包中使用，不需要原冻结索引。完整证明重放仍需要匹配索引。

## 四段默认材料与支持边界

Source / Required source context / Additional semantics / Gaps and lookup。当前源码不截断。候选仍是R06保守闭包；默认层只使用可核验规则：

1. 必要测试helper、字段、fixture、构造/初始化继续提供。
2. 异常断言任务中，若业务方法第一条语句是仅参数/常量组成的纯条件、所有收集到的调用上下文均为真、分支仅抛异常，则展示原文入口节选；完整方法仍可查询。构造/分派通常很短，继续提供全文。
3. 参数在guard之前变化、guard前存在调用/副作用、条件未知或非异常目标，保留全文。guard之后的参数交换不影响入口证明；它会使后续参数传播保守未知。
4. 只因类型初始化而加入、且没有可信调用来源的构造器声明可以延后；声明不会仅因类初始化自动执行。已调用构造、字段初始化等不会因名字或长度被删除。
5. 不满足证明时不做节选；预算缺失仍记录必须补查，缺口保留。未知效果不会因查询变成已知。

D1精确绑定及语法提供入口规则，D2断言目标决定能否应用，D3/D4保留延迟/来源/效果/未知，D5限定业务摘要及声明范围并提供完整查询。没有实现一般路径敏感解释器，不把有限IR或UNKNOWN改成确定执行结论。

参数之间的`==/!=`可能是装箱对象/引用身份比较；本轮不根据相等数值推断引用相等，保守保留全文。入口只支持已核验的参数/字面量简单检查。相关业务/基类的原始声明头按精确文件与声明owner提供，保留泛型、extends/implements，避免只给含T的成员而丢失所属类声明。仅合并来源标签、重复比较解释和缺口说明；源码内容及事实引用不合并。

重复的比较说明可以按断言位置分组；每次断言、调用、参数和顺序在当前源码及完整契约中保持独立，未合并执行事件。哈希、classId、JAR路径和完整库调用表保留在规范事实，第一层不默认展示。

骨架为源声明视图，保留顺序、泛型、注解和成员声明；方法内嵌套声明随其方法体进入片段，不要求在骨架重复出现。补充框架/类型绑定和成员角色；未知类型明确提示；原许可注释在原始源码保留。

## 缺口、验证与发布

统一记录scope/kind/code/origin/reason/impact/queryResource/availability，保留每个事件及引用身份，不按code合并事实。分别汇总源码、语义、unsupported、discovery和初始化。区分fixture未知效果、类初始化、实例初始化；未执行不表示确定状态。README、第一层、task查询和reading使用同一口径。

```powershell
& $PY -m r06 verify --index D:/runs/frozen/compiler --output D:/runs/demo
& $PY -m r06 package --index D:/runs/frozen/compiler --output D:/runs/demo --archive D:/runs/demo.zip
```

generate先在临时目录生成和验证，成功才发布公共目录；失败返回2、BLOCKED与failure.json，不发布半成品。原分析/语义工作目录保留诊断，使用新输出目录重试。输出存在、旧ZIP存在时拒绝覆盖。

验证器不调用生产select/collect；另行重建候选覆盖、闭合查询事实并重新生成父契约，核对源节选与补查。低层身份、语法、字面量与调用上下文适配器共享，由人工独立黄金覆盖不同目标/分支/副作用/重载/初始化。不是形式化独立实现或Java行为完备证明。

测试：`python -m unittest discover -s r06/tests -v`。实验驱动`r06/evaluation61.py`使用明确本机冻结路径；`r06/cost61.py`记录同范围覆盖和累计成本，属于研发复现脚本。

固定实验的重复导出可用`python -m r06.export61 --index ... --facts-bundle <旧R06/R06.1材料> --file ... --output <新目录>`。它检查缓存工件哈希与快照，只复用五份规范D2–D5数据，跳过重复生成；发布前仍由verify61从原冻结索引重新构建父事实并逐项比较。缓存不作为可信oracle，不能借此绕过验证或改写原hash。正常generate入口仍可从源码/索引完整生成。实际使用哪种入口与计时须在日志明确记录。
