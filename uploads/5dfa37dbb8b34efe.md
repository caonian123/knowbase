# 昆仑学生幼儿意外伤害保险 - NebulaGraph 索引创建语句

## 创建全文索引
```ngql
// 为保险产品名称创建全文索引
CREATE TAG INDEX idx_insurance_product_name ON insurance_product(name(10));

// 为被保主体名称创建全文索引
CREATE TAG INDEX idx_insured_subject_name ON insured_subject(name(10));

// 为保险责任名称创建全文索引
CREATE TAG INDEX idx_coverage_responsibility_name ON coverage_responsibility(name(10));

// 为责任免除名称创建全文索引
CREATE TAG INDEX idx_exclusion_name ON exclusion(name(10));

// 为理赔条件名称创建全文索引
CREATE TAG INDEX idx_claim_condition_name ON claim_condition(name(10));

// 为理赔规则名称创建全文索引
CREATE TAG INDEX idx_claim_rule_name ON claim_rule(name(10));
```

## 创建点索引
```ngql
// 为保险产品名称创建点索引
CREATE INDEX IF NOT EXISTS idx_insurance_product_name ON insurance_product(name(10));

// 为被保主体名称创建点索引
CREATE INDEX IF NOT EXISTS idx_insured_subject_name ON insured_subject(name(10));

// 为保险责任名称创建点索引
CREATE INDEX IF NOT EXISTS idx_coverage_responsibility_name ON coverage_responsibility(name(10));

// 为责任免除名称创建点索引
CREATE INDEX IF NOT EXISTS idx_exclusion_name ON exclusion(name(10));

// 为理赔条件名称创建点索引
CREATE INDEX IF NOT EXISTS idx_claim_condition_name ON claim_condition(name(10));

// 为理赔规则名称创建点索引
CREATE INDEX IF NOT EXISTS idx_claim_rule_name ON claim_rule(name(10));
```

## 创建边索引
```ngql
// 为产品包含关系创建边索引
CREATE TAG INDEX idx_product_contains_relation ON product_contains(relation(10));

// 为责任适用关系创建边索引
CREATE TAG INDEX idx_responsibility_applies_to_relation ON responsibility_applies_to(relation(10));

// 为理赔条件关系创建边索引
CREATE TAG INDEX idx_has_claim_condition_relation ON has_claim_condition(relation(10));

// 为理赔规则关系创建边索引
CREATE TAG INDEX idx_has_claim_rule_relation ON has_claim_rule(relation(10));

// 为排除关系创建边索引
CREATE TAG INDEX idx_excludes_relation ON excludes(relation(10));

// 为关联关系创建边索引
CREATE TAG INDEX idx_associated_with_relation ON associated_with(relation(10));
```

## 重建索引
```ngql
// 重建所有索引
REBUILD INDEX idx_insurance_product_name;
REBUILD INDEX idx_insured_subject_name;
REBUILD INDEX idx_coverage_responsibility_name;
REBUILD INDEX idx_exclusion_name;
REBUILD INDEX idx_claim_condition_name;
REBUILD INDEX idx_claim_rule_name;
REBUILD INDEX idx_product_contains_relation;
REBUILD INDEX idx_responsibility_applies_to_relation;
REBUILD INDEX idx_has_claim_condition_relation;
REBUILD INDEX idx_has_claim_rule_relation;
REBUILD INDEX idx_excludes_relation;
REBUILD INDEX idx_associated_with_relation;
```

## 查看索引
```ngql
// 查看所有索引
SHOW INDEXES;
```