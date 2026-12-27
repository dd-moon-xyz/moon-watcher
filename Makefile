.PHONY: devcontainer-build uv-setup start stop restart


devcontainer-build:
	docker compose -f .devcontainer/docker-compose.yml build moon-watcher-devcontainer


uv-setup:
	uv venv --clear
	uv pip install . --refresh


start:
	pm2 start && pm2 save --force

stop:
	pm2 stop moon-watcher && pm2 save --force
	pm2 flush moon-watcher

restart: stop start
