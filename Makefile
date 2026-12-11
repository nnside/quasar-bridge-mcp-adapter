.PHONY: help test lint install uninstall version

help:
	@echo "make test       юнит-тесты"
	@echo "make lint       проверка синтаксиса python и bash"
	@echo "make install    установить адаптер на этот хост"
	@echo "make uninstall  снять службу"
	@echo "make version    версии и статус"

test:
	python3 -m unittest discover -s tests -v

lint:
	python3 -m py_compile src/mcp_proxy.py
	bash -n install.sh
	@echo "lint ok"

install:
	bash install.sh

uninstall:
	bash install.sh --uninstall

version:
	bash install.sh --version
