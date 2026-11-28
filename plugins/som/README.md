# SoM 插件（决策模型）

集中管理所有 **SoM 决策模型** Provider。

```text
som/
└── mp-som-<name>/     # 每个子目录一个独立包
```

SoM 是决策模型：输入状态/上下文（可选候选动作），输出决策、评分与解释。
契约见 `packages/mp-seams/src/mp_seams/som.py`（`SomProvider.decide`）。