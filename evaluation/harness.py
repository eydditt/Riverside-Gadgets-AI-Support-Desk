"""Reporting compatibility helpers, not an agent guardrail implementation."""
import os
PRICE_INPUT='LLM_PRICE_INPUT_USD_PER_1M'
PRICE_OUTPUT='LLM_PRICE_OUTPUT_USD_PER_1M'
def prices():
    try: return {'input':float(os.environ[PRICE_INPUT]),'output':float(os.environ[PRICE_OUTPUT])}
    except (KeyError,ValueError): return None
def cost(stats,price):
    return None if price is None else (stats['input_tokens']*price['input']+stats['output_tokens']*price['output'])/1_000_000
