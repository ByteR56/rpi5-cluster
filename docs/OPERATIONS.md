# Эксплуатация

## Добавить ноду

1. Прошить Raspberry Pi OS Lite 64-bit, задать hostname `pi5-05`, статический
   `10.0.0.5`.
2. Добавить в `inventory.env`: `WORKERS="... pi5-05 10.0.0.5"`.
3. На ноде:

```bash
scp -r pi@10.0.0.1:~/rpi5-cluster ~/
cd rpi5-cluster
sudo K3S_TOKEN="$(ssh pi@10.0.0.1 'sudo cat /var/lib/rancher/k3s/server/node-token')" \
     bash bootstrap/worker.sh 10.0.0.1
```

4. На head пересобрать hostfile: `bash bootstrap/mpi.sh`.
5. Проверить: `sudo k3s kubectl get nodes`, `monitoring/dashboard.py`.

## Обновить код

```bash
cd ~/rpi5-cluster && git pull
sudo bash scripts/install-agent.sh
```

k3s и MPI обновляются отдельно; скрипты bootstrap идемпотентны,
повторный запуск не ломает установку.

## Обновить k3s

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.31.4+k3s1 sh -
```

Версию менять сразу на всех нодах. Воркеры перезапускать после head.

## Температура и throttle

```bash
vcgencmd measure_temp
vcgencmd get_throttled
```

`throttled=0x0` — всё хорошо. Если младшие биты не нулевые, было снижение
частоты из-за температуры или питания. В мониторинге это поле видно как
`throttled`.

Практика: корпус с вентилятором на 40 мм, либо активный кулер на каждой
плате. Порог throttling у Pi 5 — около 80–85 °C.

## Диагностика

| Симптом | Что проверить |
|---|---|
| `kubectl get nodes` пусто | токен, `https://HEAD:6443`, время на нодах |
| `mpirun` не видит ноды | `bootstrap/mpi.sh`, ssh без пароля, hostfile |
| Дашборд показывает offline | агент на ноде: `systemctl status rpi-cluster-agent`, порт 9101 |
| Нода перезагружается под нагрузкой | блок питания, USB-C кабель, `dmesg` |
| Всё медленно | SD-карта, температура, `iperf3` между нодами |

## Резервное копирование

Копировать нужно только свои данные и конфиги, не систему:

```bash
tar czf cluster-backup.tgz inventory.env mpi/hostfile \
    /srv/cluster --exclude='*.mp4'
```

Секреты (`inventory.env`, `run/k3s-token`) держать вне репозитория.
