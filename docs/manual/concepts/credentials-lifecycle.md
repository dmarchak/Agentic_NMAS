# Credentials: rotate and persist

A device's login credential is not one value in one place. The device holds it twice (what
it accepts now, and what it will accept after a reload), the tool holds it in its own
stores, and copies of it travel: into git, into a sealed record on a person's laptop, and in
a lab, into the files a redeploy boots. A rotation changes the device and the tool's record
together; persist makes the device's startup configuration carry it; and every other copy
has to be brought along, or it becomes the copy that locks someone out.

![Where a device's credential lives: the device's running and startup configuration on the right; the tool's inventory, credential store and git repository on the left; the emergency access backup on a person's laptop; and the golden-committed event a tool building a boot file elsewhere follows. A rotation moves the running configuration and the tool's record together, persist copies running to startup, and an export renews the emergency access backup.](diagrams/credentials-lifecycle.svg)

## Where it lives {#where}

On the device:

- **The running configuration**: the `username` line the device accepts now. After a
  rotation it is a type-9 secret, a salted hash the device generated itself.
- **The startup configuration**: what the device boots. Until it is saved, a reload brings
  back the old line, and the tool is locked out of a device it manages.

In the tool:

- **The inventory**: the password the tool signs in with, encrypted, on the device's row.
  For a device still being onboarded (no row yet), the same value lives in the device
  override store, keyed on its address.
- **The credential store**: the device's own hash, under a key naming the network, the
  device and the reference (`user_<account>_secret`). Intent names the reference, never the
  value, so a deploy renders exactly the line the device holds.
- **The repository**: the saved config carries the hash line as captured. Every older saved config and
  every fleet snapshot carries the line of its own moment.
- **A staged copy**, only during a rotation: the new password, encrypted, written before
  anything is sent and removed only once the record is written.

Away from the tool:

- **The emergency access backup**: a file sealed with a passphrase, kept on a person's laptop,
  holding each device's credential and the application's key. It is how a person reaches a
  device when the tool cannot. It is current only until the next rotation.
- **A boot file built elsewhere**, where a device boots from one (an emulator's startup
  file, say): Mercury writes none. Every commit that changes a saved config writes the *saved config
  committed* event (`<data>/events/golden-committed/<network>`, naming the devices), and the
  tool that builds such a file waits on it, so the file carries the current credential.

## A rotation moves the device and the record together {#rotate}

Rotation is one operation, run as a job that holds the device from start to finish (see
[Rotate a credential](rotate) for the screen):

1. **Preflight**. Read: the account's line, live from the device. Sent: nothing. Recorded:
   nothing. The program depends on what the device holds now, not on a stored capture.
2. **Generate and stage** (`stage`). Read: nothing. Sent: nothing. Recorded: the new
   password, encrypted, in the repository's staging area. If anything later fails, this is
   the copy that saves the device.
3. **Push** (`push`). Read: nothing. Sent: one account line, on a session already open and
   proven. Recorded: nothing yet.
4. **Verify on a fresh login** (`verify_new_credential`). Read: a new SSH login with the new
   password. Sent: nothing. Recorded: nothing. If it fails, the old line is put back on the
   held session and proven; this is the only failure that reverts the device.
5. **Record** (`commit`). Read: the running configuration, for the device's new hash.
   Sent: nothing. Recorded: the new password on this device's inventory row only (never a
   shared profile), the device's hash in the credential store, intent's reference, and the
   saved config with intent in one commit (`Source: rotation`). Only then is the staged copy
   removed.
6. **Persist** (`device_startup_config`). Read: the startup configuration, after the save.
   Sent: the device's own save. Recorded: the outcome, in the rotation record that job
   health reads. A rotation that is not persisted is a row until a later persist reads back
   correctly. The commit in step 5 has already written the golden-committed event.

A failure after step 5 never reverts the device: the rotation has happened and is recorded,
and only a copy is behind. The result names that state and its next step.

## Persist: the startup configuration {#persist}

A device boots from its startup configuration. Persist runs the device's own save, then
reads the startup configuration back: the device counts as persisted only if the startup
configuration carries every `username` line the running configuration has, verbatim. The
running line is the reference, because a salted hash cannot be recomputed from the password.

Persist is the last step of every rotation and onboarding, and a screen of its own on the
device page (see [Persist](persist)). On its own it changes no configuration and writes no
lab file.

## The startup check {#startup-check}

Every hour, `scripts/nmas-startup-check` signs in to every device with the credential the
tool holds and reads two things: the startup configuration, and the running configuration's
`username` lines. It never saves. Each device reads one of:

- **persisted**: the startup configuration carries every account line;
- **not persisted**: a reload would boot a credential the tool does not hold. This is the
  row with the most urgent action: persist the device. A read that finds the credential
  missing is asked once more, and the second read is the answer, so a save that finished
  during the first read is read whole;
- **unknown**: the device could not be read this hour, or an operation (a Save, a deploy)
  held it while the check read it, so what it read is not judged. It is never a failure of
  the whole check.
  Every unread device is in one entry naming them all. For its first two hours it is
  expected (a device booting or slow), said under *What was checked* rather than as a row;
  once a device has been unread that long, it is a warning row, "The startup check has not
  read <devices> since <time>". Neither is the same as a startup configuration that does not
  carry the credential, which is its own row.

[Needs attention](needs-attention) draws each not-persisted device with Persist as its
action.

## The emergency access backup after a rotation {#breakglass}

The emergency access backup is sealed off the host, so the tool cannot open it. What it can do is
compare: every export logs a salted digest of each device's credential (never the value),
and job health compares the newest export's digests with the credentials held now. When a
device was rotated since the export, the network's record gets one row, naming every such
device. For a day after the first rotation it misses it is a warning, "The emergency access
backup is behind: N device(s) rotated since the last export (…), since <time>; export it again
by <deadline>", every rotation of that day joining the same row; past the deadline it is
critical, "… is out of date: …, past its <deadline> deadline". A device the record has no
entry for (one added since the export) starts no clock, so that row is critical at once; so is
one whose stale device is not answering now, as the reachability check last read it ("…; edge1
is not answering, and the record cannot recover it"), since that is the case the record exists
for. Its
detail is "the record <made> holds an older credential for <devices>", and its action
**Export it on Credentials…**. Export again after every rotation, and verify the copy on the
machine that keeps it: the host logs that an export was made, never where the file went. The
record has two more rows of its own: its last download did not arrive intact, and it has not
been opened offline for 90 days (the drill). See [Break-glass export](breakglass-export).

## What a deploy or restore does to a credential {#deploy}

- **A deploy may add an account; it may never change one.** A line that would rewrite an
  account the device holds is refused before anything connects, naming the form and never
  the value.
- **A restore is held to the same rule**, and to one more: a secret the chosen moment had
  and the device no longer has (an old community, a removed account) is held back until a
  person authorises it with a reason. So a fleet snapshot older than a rotation can still be
  re-applied for everything else, and is judged unusable for the devices it would rewrite
  (see [How a fleet snapshot is earned](baselines#decay)).

## What rotation does not do

- It does not rotate a shared credential profile: only the one device's row changes.
- It does not touch the emergency access backup. That is a person's export.
- It does not revert the device for a failure to update a copy: only a failed fresh login
  reverts.
