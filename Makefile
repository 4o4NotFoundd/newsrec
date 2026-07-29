.PHONY: install data train eval api test docker-build docker-save

install:
	pip install -r requirements.txt

data:
	python -m src.generate_data

train:
	python -m src.train

eval:
	python -m src.evaluate

api:
	python -m src.api

docker-build:
	docker build -t newsrec:latest .

docker-save:
	docker save -o newsrec.tar newsrec:latest

docker-up:
	docker compose up -d

docker-down:
	docker compose down

test: data train eval
	python -m src.api &
	@sleep 2
	curl -s http://127.0.0.1:5000/health
	@kill %1 2>/dev/null || true
