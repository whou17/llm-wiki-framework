#!/bin/sh
# 回归验收样例集批量跑分器（schema/7.acceptance-cases.md）
# 用法: sh .claude/run-acceptance-cases.sh [输出文件]
# 输出: 每题的首条命中页面、召回条数、召回字符总量（JSON 行）
set -e
VAULT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$VAULT/.claude/tmp/acceptance-baseline.jsonl}"
mkdir -p "$(dirname "$OUT")"
: > "$OUT"

run_one() { # $1=编号 $2=题目
  RAW=$(COPILOT_MIYO_SEARCH_FOLDER="Clues" sh "$VAULT/.claude/skills/miyo-search/miyo-search.sh" "$2" 2>/dev/null || echo '{}')
  printf '%s' "$RAW" | python3 -c "
import sys, json
qid, q = sys.argv[1], sys.argv[2]
try:
    d = json.loads(sys.stdin.read())
    rs = d.get('results', [])
    top = rs[0]['path'].split('/',1)[-1] if rs else ''
    print(json.dumps({'id': qid, 'q': q, 'count': len(rs),
                      'top': top, 'chars': sum(len(r.get('content','')) for r in rs)},
                     ensure_ascii=False))
except Exception as e:
    print(json.dumps({'id': qid, 'q': q, 'error': str(e)}, ensure_ascii=False))
" "$1" "$2" >> "$OUT"
}

run_one Q1-1 "齐鲁师范学院的 122N 体系是什么"
run_one Q1-2 "师范类专业认证分几级，一二级的差别在哪"
run_one Q1-3 "山东省对师范类院校的师范生占比有什么要求"
run_one Q2-1 "撰写学校师德师风建设的年度工作总结，需要哪些素材"
run_one Q2-2 "起草一份学校人才工作会议的专题报告，需要哪些素材"
run_one Q2-3 "撰写应用型高校转型的调研报告，库内有哪些可用材料"
run_one Q3-1 "撰写第一议题学习中关于教育家精神的表态发言，需要哪些素材"
run_one Q3-2 "起草党委理论学习中心组关于科学家精神的领学讲话"
run_one Q3-3 "撰写教师节庆祝大会的讲话稿，需要哪些素材"
run_one Q4-1 "近十年我国教师队伍的学历结构发生了什么变化"
run_one Q4-2 "人口减量背景下师范院校面临什么挑战，有哪些应对思路"
run_one Q4-3 "山东省高等教育分类改革对应用型高校提出什么要求"
run_one Q5-1 "写一章关于教育家精神引领教师专业发展的书稿，库内有哪些理论资源"
run_one Q5-2 "写一章关于高校师德建设长效机制的论述，需要哪些政策依据"
run_one Q5-3 "写一章关于教育数字化的论述，库内有哪些可用材料"
run_one Q6-1 "申报教育家精神引领中小学教师专业发展课题，研究现状可以引用哪些文献"
run_one Q6-2 "申报高校网络意识形态风险治理课题，需要哪些政策依据和文献"
run_one Q6-3 "申报应用型高校人才培养模式改革课题，库内有哪些支撑材料"

echo "完成，结果写入 $OUT"
