.PHONY: check image
check:
	ruff check .
	python -m pytest

image:
	docker build -t inventory-api:dev --build-arg APP_VERSION=dev .
