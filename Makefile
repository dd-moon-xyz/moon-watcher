.PHONY: devcontainer-build uv-setup start stop restart


devcontainer-build:
	docker compose -f .devcontainer/docker-compose.yml build moon-watcher-devcontainer


uv-setup:
	uv sync --locked


start:
	pm2 start && pm2 save --force

stop:
	pm2 stop moon-watcher && pm2 save --force

restart: stop start
