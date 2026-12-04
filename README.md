# aprntc-robotics

**A safety system for upgrading the AI that controls robots.**
##  Watch
https://github.com/user-attachments/assets/779a278d-fd7b-474c-b7c5-192088bb7dd5

Robots are increasingly driven by trained AI models. Teams keep training new, hopefully better
versions of those models — but swapping a new model onto a real robot is risky. A model that looks
better in testing can still fail in new ways, and on a physical machine a failure can mean damage or
injury.

aprntc-robotics is the layer that answers one question safely: **"Is this new model actually better
than the one we're running now — and if so, can we switch to it, and undo the switch instantly if
it goes wrong?"**

It does not train models itself. You keep training with whatever tool you already use (for example
[LeRobot](https://github.com/huggingface/lerobot), π0, or NVIDIA Isaac). aprntc-robotics sits around
that tool and handles the testing, the decision, and the rollout.

> **Project status: early research stage.** The core decision logic and the first experiment are
> built and working. The full product (web dashboard, API, connection to real robots) is designed but
> not built yet. See [Where the project is today](#where-the-project-is-today).
---

## How it works

A few terms first:

- **Model** (also called a **policy**): the trained AI that looks at what the robot sees (camera
  images, arm position) and decides how it should move.
- **Current model**: the one running on the robot today. Internally we call it the **parent**.
- **Candidate model**: a newly trained version that might replace it. Internally, the **child**.

The system runs a repeating cycle:

```
 1. Observe     Record what the robot does while it works, including every time a person
                has to step in and correct it.
 2. Learn       Train a candidate model, focusing on the situations where the current
                model made mistakes.
 3. Test        Put both models through the same set of test scenarios in a simulator
                and compare them scenario by scenario. Also check that the candidate
                breaks no safety rules.
 4. Decide      Switch to the candidate only if it is clearly better (statistically, not
                by luck) AND a person approves.
 5. Repeat      The candidate becomes the new current model, and the cycle continues.
                Every switch is recorded and can be rolled back in one step.
```

**Example.** A warehouse robot arm picks items from a conveyor. Its model drops slippery items, and
an operator often has to take over. aprntc-robotics records those moments, a new model is trained
on them, and both models are tested on the same set of scenarios. If the new one handles the
scenarios the old one failed — without failing anything the old one got right — an engineer
approves the switch. If problems appear after the switch, it can be rolled back immediately.

The project borrows ideas from how software teams ship code safely (testing before release, gradual
rollout, instant rollback) and applies them to robot AI models.

---

## Where the project is today

**Built and tested:**
- The statistics that decide "is the candidate genuinely better, or just lucky?"
  ([`gate/stats.py`](src/aprntc_robotics/gate/stats.py)).
- The first experiment ("Milestone 0"), which checks the project's core assumption: *can a candidate
  model trained on more experience measurably beat the current model?* It runs in a simulator, so no
  physical robot is needed.

**The experiment so far.** In a simulated task where a robot arm pushes a T-shaped block onto a target
(called PushT), a deliberately weak "current" model (trained on 20 example demonstrations) is compared
against a candidate (trained on 200). Both are tested on the same 50 scenarios:

| Training length | Current model succeeds | Candidate succeeds | Verdict |
|---|---|---|---|
| 10,000 steps | 0 of 50 | 1 of 50 | Not proven — both models were undertrained |
| 50,000 steps | 0 of 50 | 9 of 50 | Not proven, but close |
| 150,000 steps | 2 of 50 | 20 of 50 | **Proven (PASS)** |

In the 150,000-step run the candidate succeeded on 20 scenarios where the current model failed, and the
current model beat the candidate on only 2. The statistics say, with 95% confidence, that the
candidate wins between 54% and 79% of the time. That is above the 50% bar, so the candidate is genuinely
better, not just lucky. The milestone needs the same result twice with different random starting
conditions (called seeds), so the next step is to repeat the run with a second seed.

**Designed, not yet built:** the web dashboard, the API, recording data from real robots, the full
multi-stage safety checks, and support for plugging in any training tool. Details are in
[`docs/DESIGN.md`](docs/DESIGN.md) and [`docs/solution-design.html`](docs/solution-design.html).

---

## Installation

You need:
- **Git**
- **Python 3.11 or newer** (tested on 3.12)

You do **not** need a robot or a graphics card (GPU) to install it, run the tests, or try the
built-in demo modes.

```bash
git clone https://github.com/ankssri/aprntc-robotics.git
cd aprntc-robotics

python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e '.[dev]' huggingface_hub
```

`huggingface_hub` provides the `hf` command, which is only needed to run the experiment on cloud
GPUs (step 3 below).

---

## Usage

### 1. Check the installation

```bash
.venv/bin/python -m pytest -m "not hw and not live"
```

All tests should pass. They need no robot, no GPU and no internet connection. (The
`-m "not hw and not live"` part skips tests that would need a physical robot or online accounts;
see [Contributing](#contributing-changing-the-code) for details.)

### 2. Try it without a GPU

**See how a result is scored**, using made-up numbers (no training involved):

```bash
.venv/bin/python scripts/spike_child_vs_parent.py --dry-run --eval-seeds 50 --seed 0
```

It prints how often each model succeeded, how many scenarios the candidate won or lost, and the
verdict. The output is labelled as synthetic, so it isn't mistaken for a real result.

**See the exact training and testing commands** the experiment would run, without running them:

```bash
.venv/bin/python scripts/spike_child_vs_parent.py --print-commands
```

### 3. Run the real experiment on cloud GPUs

Training needs a GPU. If you don't have one, you can rent one by the minute from
[Hugging Face Jobs](https://huggingface.co/docs/hub/jobs).

**One-time setup**
1. Create a [Hugging Face](https://huggingface.co) account.
2. Enable billing (a PRO plan or a payment method) — Jobs only run with a positive credit balance.
3. Create an access token with **write** permission (Settings → Access Tokens).
4. Log in from the project folder:
   ```bash
   .venv/bin/hf auth login
   ```

**Launch a run.** From the project folder, replace `YOUR_HF_USERNAME` and `hf_xxx` below, then run:

```bash
export HF_TOKEN=hf_xxx                          # your write token, used by the job to save results
RESULTS_REPO=YOUR_HF_USERNAME/aprntc-m0-test    # where the results will be saved on Hugging Face

.venv/bin/hf jobs run \
  --flavor l4x1 --timeout 8h --secrets HF_TOKEN \
  -e PARENT=5 -e CHILD=30 -e STEPS=200 -e EVAL=6 -e SEED=0 \
  -e RESULTS_REPO="$RESULTS_REPO" \
  huggingface/lerobot-gpu:latest \
  bash -c "$(cat scripts/m0_hfjob.sh)"
```

The values above are a **quick test run** (about 10–15 minutes, under US$1). It only checks that
everything works — the models are too briefly trained to produce a meaningful verdict. For a real
result, use `-e PARENT=20 -e CHILD=200 -e STEPS=50000 -e EVAL=50` (about 2–3 hours, roughly US$4 on
the `l4x1` GPU). Check current prices with `.venv/bin/hf jobs hardware`.

What the job does: installs the simulator, trains the current model and the candidate, tests both on
the same scenarios, and saves the two result files to your Hugging Face account. The log streams to
your terminal; the run is finished when it prints `M0_JOB_DONE`.

**Score the results** on your own computer (no GPU needed):

```bash
.venv/bin/hf download "$RESULTS_REPO" --repo-type dataset --local-dir data/m0/my-run
.venv/bin/python scripts/spike_child_vs_parent.py --score-from data/m0/my-run --seed 0
```

**Reading the output**

| Line | Meaning |
|---|---|
| `parent success` / `child success` | How often the current model and the candidate completed the task |
| `W/L/T` | Scenarios the candidate **W**on (current failed, candidate succeeded), **L**ost (the reverse), or **T**ied |
| `win-rate [low, high]` | How often the candidate does better, with a 95% confidence range |
| `VERDICT` | `PASS` only if the candidate succeeds more often **and** the low end of the range is above 50% — i.e. the improvement is unlikely to be luck |

More detail and troubleshooting: [`docs/M0_RUNBOOK.md`](docs/M0_RUNBOOK.md).

### 4. Optional: run on your own GPU machine

If you have a machine with an NVIDIA GPU, you can run everything there instead. Use Python 3.12,
then:

```bash
.venv/bin/pip install 'lerobot>=0.6' gym-pusht
.venv/bin/python scripts/spike_child_vs_parent.py --seed 0
```

---

## Project layout

```
src/aprntc_robotics/gate/stats.py   decides whether a candidate is genuinely better
scripts/spike_child_vs_parent.py    the first experiment: test, rehearse, and score modes
scripts/m0_hfjob.sh                 the steps that run on the cloud GPU
tests/                              automated tests
docs/                               design documents, plans, and the build log
```

## Learn more

| If you want to… | Read |
|---|---|
| See the full design, with diagrams | [`docs/solution-design.html`](docs/solution-design.html) |
| Understand the design in depth | [`docs/DESIGN.md`](docs/DESIGN.md) |
| See the plan and milestones | [`docs/ROADMAP.md`](docs/ROADMAP.md) |
| See what's done and the detailed results | [`docs/STATUS.md`](docs/STATUS.md) |
| Learn how it's tested without a robot | [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) |
| Understand the first experiment | [`docs/M0_SPIKE.md`](docs/M0_SPIKE.md) |
| See how other training tools will plug in | [`docs/FRAMEWORK_AGNOSTIC.md`](docs/FRAMEWORK_AGNOSTIC.md) |
| Read why key decisions were made | [`docs/decisions/`](docs/decisions/) |

## Contributing (changing the code)

If you want to change the code, two things apply.

### 1. Run the tests before you submit a change

The project includes automated tests: small programs that check the code still gives the right
answers. Run them from the project folder with:

```bash
.venv/bin/python -m pytest -m "not hw and not live"
```

Every test must pass before a change is accepted into the project.

**What `-m "not hw and not live"` means.** Some tests need things a normal laptop doesn't have, so
each test can carry a tag saying what it needs. The part in quotes tells the test tool which ones to
skip:

| Tag | The test needs | Run by the command above? |
|---|---|---|
| *(no tag)* | nothing but your computer | Yes |
| `sim` | the robot simulator software (installed with the project) | Yes |
| `hw` | a physical robot ("hardware") | No, skipped |
| `live` | real online accounts or paid services | No, skipped |

So the command means *"run every test except the ones that need a real robot or real online
accounts."* That way anyone can run the full check on an ordinary laptop. The same command runs
automatically on GitHub for every proposed change. (Today, all the tests fall in the first group.)

### 2. Keep the safety rules intact

A few rules protect the people and robots this software will eventually control. A change must
never weaken them:

- **Safety checks can't be skipped.** A candidate model that does worse on the safety tests is
  rejected, however well it scores otherwise.
- **A candidate on trial can't move the robot.** While a candidate is being trialled alongside the
  real robot ("shadow mode"), it only calculates what it *would* do; it has no way to send commands.
  It controls the robot only after it passes every check and a person approves it.
- **Test scenarios are never used for training.** Otherwise a model could be "taught the test" and
  look better than it is.
- **Personal data is removed on arrival.** For example, faces in camera images are blurred when the
  data is recorded.

The complete list is in [`CLAUDE.md`](CLAUDE.md) (the project's rules file, also read by AI coding
assistants).

## License and safety

Licensed under Apache-2.0.

This is research software. It is **not certified for safety-critical use**. If you use it with real
robots, you are responsible for validating it in your own setting.
