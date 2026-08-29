.PHONY: setup index test search-test search-serve adapt apply shop report

# Target names follow build.md section 8. Only the ones agents/search/,
# agents/blue/, and agents/red/ need are filled in — add the rest (site,
# personas, scoreboard, demo) as those modules land.

setup:
	python3 -m venv .venv
	.venv/bin/pip install -q --upgrade pip
	.venv/bin/pip install -q -r requirements.txt

# (Re)builds the search index from products/ (or the local fixtures if
# products/ doesn't exist yet) and confirms it loads cleanly. There's no
# on-disk index file — TF-IDF fit is fast enough to redo in-memory on
# every process start, so this is a validation step, not a cache warm.
index:
	.venv/bin/python -c "from agents.search import SearchIndex; i = SearchIndex(); print(f'indexed {len(i.products)} products from {i.products_dir}')"

test:
	.venv/bin/python -m pytest agents/search/tests/ agents/blue/tests/ agents/red/tests/ -q

search-test:
	.venv/bin/python -m agents.search.cli "$(Q)" $(K)

search-serve:
	.venv/bin/python -m agents.search.server

adapt:
	.venv/bin/python -m agents.blue.cli adapt

apply:
	.venv/bin/python -m agents.blue.cli apply

shop:
	.venv/bin/python -m agents.red.cli shop --phase $(PHASE) --set $(SET)

report:
	.venv/bin/python -m agents.red.cli report --phase $(PHASE)
