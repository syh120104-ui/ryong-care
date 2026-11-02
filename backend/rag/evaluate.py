"""Evaluate retrieval; optionally generate and save answers for later RAGAS evaluation.
Run in backend: python rag/evaluate.py --limit 3
                python rag/evaluate.py --all
                python rag/evaluate.py --all --generate
"""
import argparse
import json
from pathlib import Path

from search import search_documents

HERE = Path(__file__).resolve().parent
DATASET = HERE / 'evaluation_30.jsonl'
RESULTS = HERE.parent / 'data' / 'processed' / 'evaluation_results.jsonl'
TOP_K = 3


def load_jsonl(path):
    with path.open(encoding='utf-8') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def evaluate_retrieval(documents, item):
    """Page-level proxy: a chunk is relevant if its PDF and page match an annotated page."""
    relevant = set(item['relevant_pages'])
    retrieved_pages = [d['page'] for d in documents if d['source'] == item['source_file']]
    relevant_hits = sum(page in relevant for page in retrieved_pages)
    first_rank = next((rank for rank, page in enumerate(retrieved_pages, 1) if page in relevant), None)
    # Separate MRR calculation uses full ranking (including unmatched-source results).
    first_rank = next((i for i, d in enumerate(documents, 1)
                       if d['source'] == item['source_file'] and d['page'] in relevant), None)
    return {
        'precision_at_3_page_proxy': relevant_hits / TOP_K,
        'recall_at_3_pages': len(set(retrieved_pages) & relevant) / len(relevant),
        'mrr_at_3_pages': 1 / first_rank if first_rank else 0.0,
        'hit_at_3_pages': 1 if first_rank else 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=3, help='Evaluate first N items; default: 3')
    parser.add_argument('--all', action='store_true', help='Evaluate all 30 items')
    parser.add_argument('--generate', action='store_true', help='Also call LLM to generate answers (extra API cost)')
    args = parser.parse_args()
    items = load_jsonl(DATASET)
    selected = items if args.all else items[:args.limit]
    if args.generate:
        from generate import generate_answer
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    # Write separate files for trial/full to avoid mixing partial results.
    target = RESULTS.with_name('evaluation_results_full.jsonl' if args.all else 'evaluation_results_test.jsonl')
    stats = []
    with target.open('w', encoding='utf-8') as handle:
        for idx, item in enumerate(selected, 1):
            if args.generate:
                output = generate_answer(item['question'], disease=item['disease'], top_k=TOP_K)
                documents, answer = output['documents'], output['answer']
            else:
                documents = search_documents(item['question'], disease=item['disease'], top_k=TOP_K)
                answer = None
            metrics = evaluate_retrieval(documents, item)
            stats.append(metrics)
            record = {**item, 'answer': answer, 'contexts': [d['content'] for d in documents],
                      'retrieved': [{k: d[k] for k in ['chunk_id', 'source', 'page', 'similarity']} for d in documents],
                      'metrics': metrics}
            handle.write(json.dumps(record, ensure_ascii=False) + '\n')
            handle.flush()
            print(f"[{idx}/{len(selected)}] {item['id']} | "
                  f"정답 페이지 Top-3 포함: {'예' if metrics['hit_at_3_pages'] else '아니오'} "
                  f"| MRR: {metrics['mrr_at_3_pages']:.3f}")
    print('\n===== 검색 성능: PDF 페이지 기준의 대리지표 =====')
    for key in ['precision_at_3_page_proxy', 'recall_at_3_pages', 'mrr_at_3_pages', 'hit_at_3_pages']:
        print(f'{key}: {sum(s[key] for s in stats) / len(stats):.4f}')
    print(f'결과 파일: {target}')
    if args.generate:
        print('답변과 contexts를 저장했습니다. Faithfulness 등 LLM 평가 지표는 아직 산출하지 않았습니다.')


if __name__ == '__main__':
    main()
