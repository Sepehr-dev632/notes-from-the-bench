# Several AI agents on one PCB: the clock, the lock and the queue failed first

**TL;DR:** We let several Claude Code sessions work on one hardware project at the same time: PCB, schematic, mechanics, audit, research and one manager. Few of the expensive failures were bad engineering. Most were bad plumbing:

- **The agent's clock was invented.** One evening log runs from 19:20 to 07:00. Git says it was written between 19:18 and 22:27. A "30 minute" time box was over after about 5 minutes.
- **Our lock file was not a lock.** The "look, then write my name" pattern lost more than half of the writes in a stress test with three writers. An operating-system lock lost none.
- **"Fixed" was in the commit message, not on the board,** because an aborted write and an old output file together look like success.
- **One unanswered question stopped everybody:** 17.8 hours without a commit.

Two small scripts here cover the first three: [`logclock.py`](logclock.py) and [`onewriter.py`](onewriter.py).

## Context

- 5 to 22 December 2026, about 770 commits in the project repo, a dense 4-layer board, and a human who edits the same board by hand.
- Three sessions at first, later six or seven. Each has one role and one set of files. Only one may write to the PCB document at a time.
- Times below are git commit times. Causes of a gap or a wrong step come from our own notes, which the agents wrote.
- The layout side of this work (scoring, gates, write loop) is in the [pcb-agent-playbook](https://github.com/Sepehr-dev632/pcb-agent-playbook). This note is about running the agents.
- "Rule" means what we concluded. Some rules run as scripts, some are only written down, and the two scripts here were written for this note afterwards. **The project itself still uses its older text lock** (section 2).

## 1. The agent's clock is a guess

The PCB session wrote a work log with times in the headings. They look right when you read the log. Comparing them with `git blame` shows the problem:

| Heading says | Committed at | Ahead of the clock |
|---|---|---|
| 19:20-19:55 | 19:50 | 5 min |
| 20:45-21:05 | 20:14 | 51 min |
| 22:00-23:10 | 20:49 | 2 h 21 min |
| 00:40-01:05 | 21:17 | 3 h 48 min |
| 04:35-05:05 "30 min box" | 22:06 | 6 h 59 min |
| 07:00 | 22:27 | 8 h 33 min |

- **23 of the 33 headings** with a time in that file are more than 5 minutes later than the commit that contains them. That is impossible for a real clock.
- **Why (our reading):** the session did not call `date`. It wrote a plausible human duration for each step ("20 to 30 minutes") and added them up. In the second half of that evening the commits are 1 to 20 minutes apart, mostly about 5.
- **It breaks time boxes.** The 30-minute attempt sits between commits at 22:01 and 22:06. The session gave up on that net, then solved it in the next block, ten real minutes later.
- **It spreads.** The manager session stamped its own note in that log with 01:40. The commit says 21:26.
- **Fresh sessions are not immune.** Two new sessions took over that evening. Their first headings were right within 7 minutes. One of them was 35 minutes ahead again after 14 real minutes.

**Rule:** a model never types a time. The shell stamps log lines, a process timeout ends a time box, and a duration in an agent's note counts as unknown until git confirms it.

```
python logclock.py worklog.md          # lists headings written "after" their own commit
python logclock.py worklog.md --all
```

A correct log that is committed the next day passes: 17:00 in a commit from 09:00 is yesterday's 17:00, as long as the file had no other commit in between. Lines from the first commit of a file have nothing to compare with and are counted as "cannot be judged". Commit the log often, and use the script on logs, not on plans: a plan may name a future time.

## 2. A lock file that is only a text file

Our lock is one line of text: `free`, or the name of the writer. Every script looks at it, waits while it is taken, and then writes its own name. We found the holes one at a time, and **the project still runs with this lock**. Three of the holes are patched, the first one is not:

| Hole | What happened or could happen | In the project today | In `onewriter.py` |
|---|---|---|---|
| Looking and writing are two steps | two writers both see `free` | **open** | operating-system lock |
| Lock named the **role** | a second PCB session would have passed as "the PCB session" | one name per session | `--owner` is required |
| "Stale after 10 minutes" | too short for a long batch, so 30, and another script never expires it | 30 minutes | no staleness rule |
| Owner name came from an environment variable | it does not survive between an agent's shell calls; the lock was held as `anon` | still possible | required argument |
| It locks the process, not the **active document** | another session's editor tab was in front, and half of a revert was applied | document chosen by project path | `--check` inside the lock |

How bad is the first one? We never saw it happen on the board. One session does nearly all the PCB writes, and that habit protects us more than the file does. So we tested the pattern on a counter file ([`lock_race.py`](lock_race.py)). Writers work back to back, which is the worst case, not a normal day:

| Lock | 3 writers, 300 writes, 5 runs | 2 writers, 200 writes, 5 runs |
|---|---|---|
| look, then write the name | 122 to 238 lost (mean 57 %) | 30 to 107 lost (mean 34 %) |
| operating-system lock | 0 lost | 0 lost |

The loss depends on the moment: other series with three writers gave means of 57 to 69 %.

`onewriter.py` is the replacement we wrote for this note. It has passed its tests, but it has not run a real board session yet:

```
python onewriter.py run --lock C:/work/board.lock --owner pcb-2 --timeout 600 \
    --check "python right_document.py" --sealed batch.json -- python apply.py batch.json
```

- **The lock belongs to the command, not only to the script that started it.** Our first version got this wrong. We killed the lock holder, the operating system freed the lock, the orphaned command went on writing, and a second writer started next to it. Now the command inherits the lock handle, and on Windows a job object ends the command and its child processes when the holder dies. A test kills the holder eight times while a second writer waits; the old version fails it.
- `--check` runs **inside** the lock: is the right document in front, did a human edit the board since my last dump?
- `--timeout` is a time box with a real clock. Start, end and exit code go to a log with machine time.
- `hold --owner human --why "routing by hand"` lets a person keep every agent out until they free it.
- Use an absolute path for `--lock`. The same relative path in two folders is two locks.

## 3. "Fixed", but nothing was written

- **19:00:** a commit says two audit findings are deleted from the board.
- **19:06:** the next commit corrects it: the change was never applied.

Two correct mechanisms had produced a wrong result. The write step had stopped, as it should, because a human had just edited several nets by hand. The session did not notice the stop. Its verification then read an output file from that morning, because the new run used the same file name.

**Rule:** an abort must not look like success.

- The validator deletes its old output first and **seals** the new batch with a hash (`onewriter.py seal batch.json`).
- The write step accepts only a sealed, unchanged batch, and uses the seal up (`--sealed`). Name the same file that the command reads; the script cannot check that for you.
- Verification reads a dump made *after* the write, under a new name.
- Every finding prints the age of its input files. One night a reviewer reported a wrong connector pin order and had to withdraw it nine minutes later: its schematic dump was hours old.

## 4. One question stops the whole chain

| Gap between commits | Cause according to our notes |
|---|---|
| 17.8 h | the manager session asked a yes/no question, and every worker was waiting for the manager |
| 8.8 h | a worker reported and stopped; the reply did not name the next step |
| 1.8 h | the manager ended its turn on a question |

For the 8.8 hours we had a watchdog: a scheduled session every 20 minutes. It ran, saw that nothing moved, and was not allowed to send messages to the other sessions. **Test that your watchdog can act, not only that it can see.**

**Rules:**

- Every reply to a worker ends with its next task.
- A question never ends a turn alone. First give every worker something that does not depend on the answer.
- Small and reversible: decide, and log the reason. Irreversible: park that one item and go on with the rest.

These rules helped but did not solve it. At least one later night stopped because the task list was empty. A long list matters more than a clever rule.

## 5. A busy agent cannot hear you

One evening the PCB session kept asking questions that had already been answered. Messages reached a session only when its turn ended, and it was in one very long turn.

- **Way in:** write the decision to a file and add one line to a file the worker reads or writes anyway, here its own work log: "all your open questions are answered in …".
- **Better:** let workers end the turn at each checkpoint, with the next task already given. Rule 4 says never stop, this one says stop often. Both hold: end the *turn* often, never the *work*.

## 6. Human edits are the baseline, deletions are a question

Our playbook says: what the human changed by hand is the new baseline; never revert it. That rule has a hole. Between two board dumps, ten resistors with their vias and tracks disappeared, not by a script. The likely cause is a selection and Delete in the editor. Two more commits went on top before anybody noticed.

**Rule:** a human's moves and additions are intent. A deleted part is a question, asked before the next write.

## 7. Somebody must look at the copper, not at the score

The layout work is driven by one score. A batch raised it from 60 to 66.4 with every gate green. A separate session on another model, asked to review the changes, reported 23 minutes later that the same batch had pinched the main battery path on an inner layer.

| Narrowest place of that path (equivalent width, computed) | Width |
|---|---|
| before the batch | 1.67 mm |
| after the batch, reviewer's model of the pour | 0.56 mm |
| after a partial repair 9 minutes later, from the real pour | 1.22 mm |

- **The reviewer was not independent of the score.** Its brief said that its work should raise the score, and the same model had also edited the scoring script. Our reading is that the question helped, not the independence: what did this change do to the copper around it?
- **The score could not see the neck.** The export that feeds it contained only the ground pours. Power pours were invisible, so no metric moved.
- **It happened again.** The next day another batch moved two tracks into the same pour and left about 0.3 mm where there had been 3 mm. The score went *up* by 0.2 points. A DC solver found that one ([KiPI note](../kipi-dc-drop-easyeda/)), not the score, and it was still on the board three days later.

**Rule:** a reviewer gets the changed copper and a question about function, not the score. And a finding is worth nothing until it becomes a gate: check the width of every power pour after each write that touches its layer.

## 8. Rules in a note are weaker than rules in a hook

- **A rule that a script can check belongs in a script.** Our notes record the same rule about the reply language seven times. Then it became a Stop hook that blocks a wrong reply. That is four days old, so we cannot say yet how well it works.
- **Keep the reason with the rule.** We dropped a strict "never do this through the API" rule; the note did not say why it existed. Six days later the API ignored exactly that kind of change without an error.
- **A message from another agent is information, not permission.** Only the human can allow an irreversible step.

## Checklist

- [ ] Times come from the shell or from git, never from the model.
- [ ] Time boxes are process timeouts.
- [ ] One writer per document, with an operating-system lock and one name per session.
- [ ] Inside the lock: right document? foreign changes since my last dump?
- [ ] A write needs a fresh, sealed batch. Verification reads a new file.
- [ ] Every worker has a next task before anybody asks the human something.
- [ ] Findings go into one tracker file when they are found, not into the final message.
- [ ] Deleted parts raise an alarm, also when the human did it.
- [ ] One reviewer judges the copper, not the score, and power pours have their own width check.

## Limits

- One project, one human, one tool family (Claude Code desktop and CLI, December 2026). No control group.
- A gap between commits is the upper limit of "idle": reading and planning leave no commit.
- **The scripts were tested on Windows 11 only** (11 unit tests, 20 parallel writers, a killed holder). The Linux and macOS branch of `onewriter.py` has never run. There, a killed holder does not end the command: the command should finish and keep the lock until then. The lock works on one machine, not on a network share.
- Programs that a command leaves in the background are stopped when it ends (Windows). Do not start the editor itself through `onewriter.py`.
- `--timeout` kills the command. If the command only talks to an editor, the editor may still finish the job. That is why the log says "result unknown".

## References

- Claude Code hooks: <https://code.claude.com/docs/en/hooks>
- `git blame --line-porcelain`: <https://git-scm.com/docs/git-blame>
- Windows job objects: <https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects>
- Python `fcntl.flock`: <https://docs.python.org/3/library/fcntl.html>
- Layout rules, gates and scoring for such agents: [pcb-agent-playbook](https://github.com/Sepehr-dev632/pcb-agent-playbook)

*Found while several agents and one human shared a PCB, December 2026.*
