# rpi5-cluster — несколько Raspberry Pi 5 как одна вычислительная система

[![ci](https://github.com/ByteR56/rpi5-cluster/actions/workflows/ci.yml/badge.svg)](https://github.com/ByteR56/rpi5-cluster/actions/workflows/ci.yml)

Практическая сборка кластера из двух и более Raspberry Pi 5: общая сеть,
общий диск, MPI для параллельных расчётов и k3s для контейнеров. Плюс
мониторинг, бенчмарки и несколько готовых задач, которые можно запускать.

![Схема кластера](docs/architecture.png)

## Что внутри

| Слой | Чем делаем | Зачем |
|---|---|---|
| Сеть | гигабитный коммутатор, статические IP | все ноды видят друг друга напрямую |
| Оркестрация | k3s (лёгкий Kubernetes) | контейнеры на всех нодах как на одной машине |
| Расчёты | OpenMPI + mpi4py | одна задача на все ядра кластера |
| Общий диск | NFS `/srv/cluster` | один каталог на всех нодах |
| Мониторинг | agent.py + dashboard.py + web.py | температура, CPU, память, сеть |
| Замеры | sysbench, iperf3, MPI scaling | понять реальную производительность |

## Железо

Минимум — две платы. Ниже пример на четыре ноды.

| Позиция | Кол-во | Комментарий |
|---|---|---|
| Raspberry Pi 5 (4/8/16 GB) | 2+ | 4 ядра Cortex-A76 на каждую |
| microSD 32 GB или USB SSD | по числу нод | SSD заметно быстрее и надёжнее |
| Блок питания 5 V / 5 A (USB-C) | по числу нод | дешёвые 3 A дают просадки и throttle |
| Активное охлаждение | по числу нод | без него Pi 5 греется и снижает частоту |
| Гигабитный коммутатор | 1 | хватит неуправляемого на 5 портов |
| Патч-корды Cat 5e/6 | по числу нод | короткие, 0.5–1 м |
| Корпус/стойка | опционально | любая полка, лишь бы продувалось |

Ориентир по питанию: одна Pi 5 под нагрузкой — до 5 А по 5 В, то есть
до 25 Вт. Четыре ноды — блок питания или несколько блоков суммарно от 100 Вт.

## Сеть

```
                    +-------------------+
                    |   gigabit switch  |
                    +---------+---------+
                              |
        10.0.0.0/24 ----------+---------- 1 GbE
          |                   |                   |
     pi5-head            pi5-02              pi5-03 ...
     10.0.0.1            10.0.0.2            10.0.0.3
```

- Статические IP на проводном интерфейсе, Wi-Fi лучше выключить.
- Имена нод: `pi5-head`, `pi5-02`, `pi5-03`, ...
- Все в одной подсети `10.0.0.0/24`, без VLAN и маршрутизации.
- SSH-ключи с head на все воркеры, вход по паролю выключить.

## Быстрый старт

### 1. Подготовить ноды

На каждую плату — Raspberry Pi OS Lite 64-bit. В `raspi-config`:

```bash
sudo raspi-config
# System Options -> Hostname: pi5-head / pi5-02 / ...
# Interface Options -> SSH: enable
# Performance Options -> Fan: по необходимости
```

Статический IP (пример для `pi5-02`), `/etc/systemd/network/10-eth0.network`:

```ini
[Match]
Name=eth0

[Network]
Address=10.0.0.2/24
Gateway=10.0.0.1
DNS=1.1.1.1
```

```bash
sudo systemctl enable --now systemd-networkd
```

### 2. Разложить проект

На head:

```bash
git clone https://github.com/ByteR56/rpi5-cluster.git
cd rpi5-cluster
cp inventory.example.env inventory.env
nano inventory.env        # HEAD_IP, WORKERS, пользователь, ключ
```

На воркеры проект можно не клонировать целиком — достаточно скопировать
каталог `bootstrap/`, `scripts/`, `systemd/` и `monitoring/agent.py`.
Проще всего:

```bash
scp -r rpi5-cluster pi@10.0.0.2:~/
```

### 3. Head-нода

```bash
sudo bash bootstrap/head.sh
```

Скрипт ставит k3s server, OpenMPI, mpi4py, NFS-экспорт, агент мониторинга
и сохраняет токен в `run/k3s-token`.

### 4. Воркеры

Скопировать токен с head и запустить:

```bash
scp pi@10.0.0.1:~/rpi5-cluster/run/k3s-token ./run/k3s-token
sudo bash bootstrap/worker.sh 10.0.0.1
```

Или без копирования файла:

```bash
sudo K3S_TOKEN="$(ssh pi@10.0.0.1 'sudo cat /var/lib/rancher/k3s/server/node-token')" \
     bash bootstrap/worker.sh 10.0.0.1
```

### 5. Проверка

```bash
# Kubernetes видит все ноды
sudo k3s kubectl get nodes

# MPI видит все ядра
bash bootstrap/mpi.sh

# Общий диск
bash bootstrap/nfs.sh
```

## Что можно запускать

### MPI: одна задача на все ядра

```bash
mpirun --hostfile mpi/hostfile -np 16 python3 mpi/pi_monte_carlo.py 2000000
mpirun --hostfile mpi/hostfile -np 16 python3 mpi/ping.py
```

`pi_monte_carlo.py` — метод Монте-Карло, `ping.py` — проверка связности
и грубая оценка задержки между рангами.

### k3s: контейнеры на всех нодах

```bash
sudo k3s kubectl apply -f examples/k3s-job.yaml
sudo k3s kubectl get pods -o wide
sudo k3s kubectl logs -f job/pi-monte-carlo
```

### NFS: общий каталог

```bash
ls /srv/cluster
echo hello > /srv/cluster/test.txt     # видно на всех нодах
```

### Параллельное кодирование видео

```bash
bash examples/ffmpeg_parallel.sh input.mp4 23
```

Видео режется на сегменты, каждый кодируется на своей ноде, потом
склеивается в `out.mp4`. Нужен `ffmpeg` и смонтированный NFS.

## Мониторинг

Агент на каждой ноде отдаёт JSON:

```bash
curl http://10.0.0.2:9101/metrics
```

Терминальный дашборд (без зависимостей):

```bash
python3 monitoring/dashboard.py --inventory inventory.env
```

Веб-дашборд (FastAPI):

```bash
pip install -r requirements.txt
python3 monitoring/web.py --nodes 10.0.0.1 10.0.0.2 10.0.0.3
# http://127.0.0.1:8080
```

Без железа — режим симулятора, на нём снят скриншот:

```bash
python3 monitoring/web.py --sim 4
```

![Веб-дашборд](docs/dashboard.png)

## Бенчмарки

Важно: **числа на графиках ниже — демонстрационные**, они показывают формат
отчёта, а не замер конкретных плат. Реальные цифры появятся после запуска
скриптов на своём кластере.

```bash
bash bench/run.sh            # CPU, память, температура, iperf3
bash bench/mpi_scaling.sh    # масштабирование MPI: 4, 8, 12, 16 рангов
python3 bench/plot.py        # графики в docs/charts/
```

![Масштабирование MPI](docs/charts/scaling.png)

![CPU по нодам](docs/charts/cpu.png)

![Сеть](docs/charts/network.png)

Пока CSV нет, `bench/plot.py` рисует демо-данные с водяным знаком
`DEMO DATA - NOT MEASURED`. Как только появятся `bench/results/*.csv`,
водяной знак исчезает и графики строятся по фактическим замерам.

## Структура репозитория

```
bootstrap/        head.sh, worker.sh, mpi.sh, nfs.sh, common.sh
scripts/          install-agent.sh
mpi/              pi_monte_carlo.py, ping.py, hostfile.example
bench/            run.sh, mpi_scaling.sh, plot.py
monitoring/       agent.py, dashboard.py, web.py, sim.py, static/
examples/         k3s-job.yaml, ffmpeg_parallel.sh
systemd/          rpi-cluster-agent.service
docs/             architecture.png/svg, dashboard.png, charts/, make_figures.py
tests/            smoke-тесты
inventory.example.env
Makefile
```

## Ограничения и грабли

- **Память не объединяется.** Каждая нода считает в своей RAM; MPI-программа
  должна явно раскладывать данные по рангам. Это не одна машина на 32 ГБ.
- **Сеть — 1 Гбит/с.** Для MPI с интенсивным обменом это узкое место.
  Считай локально, обменивайся редко и маленькими порциями.
- **SD-карты медленные и умирают.** Для кластера — USB SSD или NVMe HAT.
- **Перегрев.** Pi 5 без обдува уходит в throttle уже под длительной нагрузкой.
  Смотри `temp_c` и `throttled` в мониторинге.
- **Питание.** Просадки по 5 В дают спонтанные перезагрузки. Не питай четыре
  платы от одного дешёвого хаба.
- **k3s и MPI — разные вещи.** k3s удобен для сервисов и пакетных задач,
  MPI — для плотных расчётов. Держи их раздельно, не тащи MPI в контейнеры
  без необходимости.

## Безопасность

- Только SSH-ключи, `PasswordAuthentication no`.
- Не выставляй k3s API (`6443`) и агент (`9101`) в интернет.
- `inventory.env`, `run/k3s-token`, `*.key` — не коммитить (уже в `.gitignore`).
- Для домашней сети достаточно, для публичной — VPN или Tailscale.

## Лицензия

MIT. См. [LICENSE](LICENSE).
