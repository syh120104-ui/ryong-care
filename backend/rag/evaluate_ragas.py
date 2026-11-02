"""RAGAS v0.4.3 evaluation of saved RAG answers; does not regenerate answers.
Run from backend: python rag/evaluate_ragas.py --limit 1
                  python rag/evaluate_ragas.py --all
"""
import argparse
import asyncio
import json
import math
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecisionWithReference,
    ContextRecall,
    Faithfulness,
)

BACKEND = Path(__file__).resolve().parent.parent
SOURCE = BACKEND / 'data' / 'processed' / 'evaluation_results_full.jsonl'
TARGET = BACKEND / 'data' / 'processed' / 'ragas_scores.jsonl'
METRIC_NAMES = ('faithfulness', 'answer_relevancy', 'context_precision', 'context_recall')


def read_jsonl(path):
    with path.open('r', encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


async def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--limit', type=int, help='Evaluate first N records (suggest --limit 1 for test)')
    group.add_argument('--all', action='store_true', help='Evaluate all records')
    args = parser.parse_args()

    if not SOURCE.exists():
        raise FileNotFoundError(f'Saved RAG answers not found: {SOURCE}')
    records = read_jsonl(SOURCE)
    if not args.all:
        if args.limit < 1:
            parser.error('--limit must be >= 1')
        records = records[:args.limit]
    if not all(r.get('answer') and r.get('contexts') and r.get('ground_truth') for r in records):
        raise ValueError('Some records lack answer, contexts or ground_truth')

    load_dotenv(BACKEND / '.env')
    key = os.getenv('LLM_API_KEY')
    if not key:
        raise ValueError('LLM_API_KEY is missing from backend/.env')
    async_client = AsyncOpenAI(api_key=key, timeout=90.0, max_retries=2)

    llm = llm_factory('gpt-4o-mini', client=async_client)

    embeddings = embedding_factory(
        'openai',
        model='text-embedding-3-small',
        client=async_client,
        interface='modern'
    )

    scorers = {
        'faithfulness': Faithfulness(llm=llm),
        'answer_relevancy': AnswerRelevancy(llm=llm, embeddings=embeddings),
        'context_precision': ContextPrecisionWithReference(llm=llm),
        'context_recall': ContextRecall(llm=llm),
    }

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    completed = {r['id']: r for r in read_jsonl(TARGET)} if TARGET.exists() else {}
    for i, record in enumerate(records, 1):
        item_id = record['id']
        previous = completed.get(item_id, {})
        scores = dict(previous.get('scores', {}))
        kwargs_by_metric = {
            'faithfulness': dict(user_input=record['question'], response=record['answer'],
                                 retrieved_contexts=record['contexts']),
            'answer_relevancy': dict(user_input=record['question'], response=record['answer']),
            'context_precision': dict(user_input=record['question'],
                                      retrieved_contexts=record['contexts'],
                                      reference=record['ground_truth']),
            'context_recall': dict(user_input=record['question'],
                                   retrieved_contexts=record['contexts'],
                                   reference=record['ground_truth']),
        }
        for name in METRIC_NAMES:
            if name in scores and isinstance(scores[name], (int, float)) and math.isfinite(scores[name]):
                continue
            print(f'[{i}/{len(records)}] {item_id}: {name} 평가 중', flush=True)
            try:
                result = await scorers[name].ascore(**kwargs_by_metric[name])
                score = float(result.value)
                if not math.isfinite(score):
                    raise ValueError(f'Non-finite score: {score}')
                scores[name] = score
            except Exception as exc:
                print(f'  평가 실패: {type(exc).__name__}: {exc}', flush=True)
                # Keep earlier successful scores, but stop rather than silently skewing averages.
                break
            # Append checkpoint after each metric; latest entry per ID wins on reload.
            with TARGET.open('a', encoding='utf-8') as out:
                out.write(json.dumps({'id': item_id, 'disease': record['disease'], 'scores': scores}, ensure_ascii=False) + '\n')
            print(f'  {name}: {score:.4f}', flush=True)
            await asyncio.sleep(1)

    latest = {r['id']: r for r in read_jsonl(TARGET)} if TARGET.exists() else {}
    print('\n===== 저장된 평가 평균 =====')
    for name in METRIC_NAMES:
        values = [latest[r['id']]['scores'][name] for r in records
                  if r['id'] in latest and name in latest[r['id']]['scores']]
        print(f'{name}: {sum(values)/len(values):.4f} ({len(values)}/{len(records)}문항)' if values else f'{name}: 아직 없음')
    print(f'결과 파일: {TARGET}')
    await async_client.close()

if __name__ == '__main__':
    asyncio.run(main())
