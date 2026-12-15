export const CATEGORY_LABELS: Record<string, string> = {
  // 后端险种编码（SMALLINT）
  '1': '医疗险',
  '2': '重疾险',
  '3': '寿险',
  '4': '意外险',
  // 兼容 Agent 侧仍可能返回的旧字符串词表
  critical_illness: '重疾险',
  medical: '百万医疗险',
  accident: '意外险',
  life: '寿险',
};

export function formatCategoryLabel(value: unknown): string {
  if (value === null || value === undefined) return '保险产品';
  const key = String(value);
  return CATEGORY_LABELS[key] ?? key;
}
