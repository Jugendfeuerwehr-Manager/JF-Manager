# Entwicklung und Prüfung. Produktion (Installation, Updates, Sicherungen)
# läuft ausschließlich über jfctl: docs/operations/ops-jfctl.md
.PHONY: help dev-up dev-down dev-logs sso-up sso-up-app sso-down sso-probe sso-test sso-handbook ops-check release-local

help: ## Diese Hilfe
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

dev-up: ## Lokale Container aus dem Quellcode bauen und starten (nur Entwicklung, dev/.env)
	docker compose -f dev/compose.yml up -d --build

dev-down: ## Lokale Entwicklungscontainer stoppen
	docker compose -f dev/compose.yml down

dev-logs: ## Protokolle der Entwicklungscontainer
	docker compose -f dev/compose.yml logs -f $(ARGS)

sso-up: ## Keycloak und authentik für die SSO-Entwicklung starten (dev/sso/README.md)
	dev/sso/scripts/up.sh

sso-up-app: ## Wie sso-up, zusätzlich JF-Manager aus dem Arbeitsstand
	dev/sso/scripts/up.sh --app

sso-down: ## SSO-Entwicklungsumgebung stoppen
	docker compose -f dev/sso/compose.yml --profile app down

sso-probe: ## Verhalten beider Identity Provider messen (schreibt dev/sso/claims-matrix.md)
	node dev/sso/scripts/claims-probe.cjs

sso-test: ## An- und Abmeldung sowie Einrichtungsassistent mit beiden Identity Providern prüfen
	NODE_EXTRA_CA_CERTS=dev/sso/.ca/root.crt node dev/sso/scripts/jf-login.cjs
	NODE_EXTRA_CA_CERTS=dev/sso/.ca/root.crt node dev/sso/scripts/jf-logout.cjs
	NODE_EXTRA_CA_CERTS=dev/sso/.ca/root.crt node dev/sso/scripts/jf-wizard.cjs

sso-handbook: ## SSO nach Handbuch einrichten und dessen Bilder aufnehmen
	NODE_EXTRA_CA_CERTS=dev/sso/.ca/root.crt node dev/sso/scripts/handbook-shots.cjs

ops-check: ## ShellCheck und bats-Tests des Betriebswerkzeugs
	shellcheck -x ops/jfctl ops/lib/*.sh ops/release/build-release.sh ops/proxmox/jf-lxc.sh
	bats ops/tests

release-local: ## Releasepaket aus dem Arbeitsstand bauen (nur Tests): make release-local VERSION=0.0.1
	ops/release/build-release.sh --version $(VERSION) --out dist/release --ref WORKTREE
