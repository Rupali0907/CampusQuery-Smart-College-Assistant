import time
from app.agent import create_agent

if __name__ == '__main__':
    agent = create_agent()
    sample = [{'role': 'user', 'content': 'What are the timings of the Central Library?'}]

    t0 = time.perf_counter()
    agent.run(sample)
    cold = time.perf_counter() - t0

    t1 = time.perf_counter()
    agent.run(sample)
    warm = time.perf_counter() - t1

    print(f'Live LLM Response Time : {cold:.2f}s')
    print(f'Cached Response Time   : {warm:.4f}s')
