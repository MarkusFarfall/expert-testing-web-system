#!/bin/bash
# Обновление бота на ВДС: копируем код и перезапускаем службу.
# Пароль сервера передаётся только через окружение:  SSHPASS='...' ./deploy-bot.sh
set -e
H="${HOST:-root@212.193.5.193}"
: "${SSHPASS:?Укажите пароль сервера в переменной SSHPASS}"
command -v sshpass >/dev/null || { echo "нужен sshpass"; exit 1; }
sshpass -e ssh "$H" 'mkdir -p /root/ktpp-bot/data'
# bot.py — точка входа, ktpp_bot/ — пакет с модулями (кэш __pycache__ не копируем)
sshpass -e ssh "$H" 'mkdir -p /root/ktpp-bot/ktpp_bot'
tar -C "$(dirname "$0")" --exclude=__pycache__ -cf - bot.py ktpp_bot | sshpass -e ssh "$H" 'tar -C /root/ktpp-bot -xf -'
sshpass -e ssh "$H" 'systemctl restart ktpp-bot; sleep 2; systemctl is-active ktpp-bot'
echo "бот обновлён"
