# Parallel 2D heat diffusion with MPI over Tailscale

USJ | Parallel Programming

- Robin Ghassibeh (231463)
- Michel Abou Rahal (230952)
- Elio Maroun (230316)

We simulate how heat spreads over a square plate with an explicit finite-difference scheme.
There are three versions of the solver: serial, MPI with row strips and MPI with 2D blocks.
All three write exactly the same output. The MPI versions run on a cluster of three Ubuntu
24.04 VMs, one per laptop, connected through Tailscale.

## What is in the repository

| Path | Contents |
|---|---|
| src/ | the solver: serial, strips and blocks |
| tools/ | hello world and ping-pong programs |
| scripts/ | test, measurement, plotting and demo scripts |
| results/ | raw outputs, tables and plots |
| llm_log/ | AI log and logging rules |
| hosts.example | example hostfile |
| Report.docx | the report |
| Heat_Equation_Solutions.pdf | background-notes solutions |

## Build

Use the same folder on every VM (we use /home/mpi/heat-mpi).

    sudo apt install build-essential cmake git openmpi-bin libopenmpi-dev python3-numpy python3-matplotlib
    cmake -S . -B build
    cmake --build build

## Run

On one VM:

    ./build/heat --case 1 --N 512 --steps 500 --decomp serial
    mpirun -np 4 --use-hwthread-cpus ./build/heat --case 1 --N 512 --steps 500 --decomp blocks

On the cluster, with passwordless SSH between the VMs and your VM names in a file called hosts:

    mpirun -np 10 --hostfile hosts --map-by node \
      --mca oob_tcp_if_include tailscale0 --mca btl_tcp_if_include tailscale0 \
      --mca btl self,vader,tcp --bind-to none \
      ./build/heat --case 2 --N 1024 --steps 500 --decomp blocks --out u.bin

## Options

| Option | Meaning | Default |
|---|---|---|
| --case 1, 2 or V | 1: all edges hot. 2: top and bottom hot. V: test with exact solution | 1 |
| --N n | grid intervals in each direction | 64 |
| --r r | r = dt / h^2, at most 0.25 | 0.25 |
| --T t | final time (give --T or --steps) | |
| --steps n | number of time steps | |
| --out file | write the final grid as raw doubles, row by row | none |
| --decomp d | serial (1 process), strips or blocks | serial |
| --allow-unstable | allow r > 0.25, for the instability experiment | off |
| --dump-local | print each process's local array with ghost rows | off |

To draw an output file: `python3 scripts/plot_field.py u.bin 1024`

## Experiments

| Experiment | Scripts | Results |
|---|---|---|
| Network latency and bandwidth, within each VM and between every pair | run_pingpong.sh, fit_pingpong.py | results/raw/pingpong |
| Convergence, N = 16 to 256, observed order 2 | run_convergence.sh, plot_convergence.py | results/convergence |
| Time step above the stability limit | run_unstable.sh, plot_unstable.py | results/unstable |
| Strips and blocks against serial, 138 of 138 identical | run_compare.sh | results/compare |
| Heat maps of cases 1 and 2 | run_heatmaps.sh, plot_heatmaps.py | results/heatmaps |
| Serial speed of each VM, N = 512 to 8192 | run_baseline.sh | results/perf |
| Strong and weak scaling, up to 10 processes | run_perf.sh, analyze_perf.py | results/perf |
| Background-notes computations | math_tasks.py | results/math_tasks |

The scaling study has 402 runs with 200 steps and r = 0.25, each case repeated 3 times.
Most of the time goes into communication over Tailscale, so we only gain speed when the
processes stay on one VM.

sync_and_build.sh copies the code to the other VMs and builds it. The scripts use our VM
names and folder.

## Demo

From the project folder on Robin's laptop:

    python scripts\demo_window.py

Or without the window (case, N, P, final time, strips or blocks):

    .\scripts\demo.ps1 1
    .\scripts\demo.ps1 2 64 6 0.02 strips

Both run on the three VMs, compare the result with the serial version and show the heat map.
The window and the scripts behind it are demo_window.py, demo.sh and plot_demo.py.
