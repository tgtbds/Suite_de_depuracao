---
name: project-skills
description: "Mapa de skills e MCPs selecionados para este projeto (Suite de Depuração Android). Consulte antes de tarefas especializadas para saber qual skill abrir sob demanda no acervo central."
---

# Mapa de Skills do Projeto — Suite de Depuração Android

- **Objetivo / Stack:** Aplicação desktop híbrida (Windows + Linux) em Python com CustomTkinter, pystray, Pillow, PyInstaller e Inno Setup para gerenciar dispositivos Android via ADB (USB e Wi-Fi/mDNS), espelhamento/webcam OBS via scrcpy e internet reversa USB via gnirehtet.
- **Acervo central:** `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/`
- **Skills customizadas:** `/mnt/nvme-secundario/Dev/Antigravity-Archive/custom-skills/`

> **Como usar:** Leia o `SKILL.md` da skill relevante sob demanda apenas quando a tarefa exigir. Não carregue todas as skills de uma vez.

## Skills Ativas como Symlink (disponíveis direto no `@`)

| Skill | Quando usar | Caminho no acervo |
| :--- | :--- | :--- |
| `python-patterns` | Padrões de arquitetura, tipagem, concorrência e boas práticas Python para a base do app (`src/`). | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/python-patterns/SKILL.md` |
| `systematic-debugging` | Diagnóstico estruturado de causa raiz para falhas de processos externos (`adb`, `scrcpy`, `gnirehtet`), UI e diferenças Windows/Linux. | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/systematic-debugging/SKILL.md` |
| `python-testing-patterns` | Testes com `pytest`, fixtures e mocking (ex.: `subprocess` e persistência em `devices.json`). | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/python-testing-patterns/SKILL.md` |

## Skills Sob Demanda (ler direto do acervo quando necessário)

| Skill | Quando usar | Caminho no acervo |
| :--- | :--- | :--- |
| `uxui-principles` | Revisão de usabilidade, hierarquia visual e antipadrões ao evoluir o painel contextual CustomTkinter. | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/uxui-principles/SKILL.md` |
| `python-packaging` | Apoio ao empacotamento, estrutura de build (`PyInstaller`, `.spec`, Inno Setup) e distribuição. | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/python-packaging/SKILL.md` |
| `bash-linux` | Manutenção segura dos scripts Linux (`run_linux.sh`, `build_linux.sh`) e integração com o sistema. | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/bash-linux/SKILL.md` |
| `pre-release-review` | Checklist pré-release antes de publicar novas versões no GitHub Releases. | `/mnt/nvme-secundario/Dev/Antigravity-Archive/agentic-awesome-skills/skills/pre-release-review/SKILL.md` |

## MCPs do Projeto

| MCP | Escopo | Quando usar |
| :--- | :--- | :--- |
| `github-mcp-server` | `projeto (.agents/plugins/project-mcps/)` | Gerenciar issues, pull requests, repositório e releases no GitHub (`tgtbds/Suite_de_depuracao`). Requer Docker ativo. |
| `context7` | `global` | Consultar documentação atualizada de bibliotecas Python (`CustomTkinter`, `pystray`, `PyInstaller`) e ferramentas. |
