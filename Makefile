.PHONY: sync lint format test evals demo clean

sync:
	uv sync --extra dev

lint:
	uv run ruff check src tests

format:
	uv run ruff format src tests

test:
	uv run pytest -v

evals:
	uv run python evals/run_evals.py

demo:
	uv run socialmind import examples/sample_chat.jsonl
	uv run socialmind contacts
	uv run socialmind search --contact Alice --query 周末
	uv run socialmind analyze --contact Alice --days 30
	uv run socialmind reply --contact Alice --message "周末有空一起喝咖啡吗？"

clean:
	rm -rf .pytest_cache .ruff_cache dist build
