# SDN

A network's SDN controllers and the flow tables of the switches they manage, under Services.
The sidebar's SDN opens it for the network you are on (`/v2/sdn?list=<network>`). Its tabs are
**Controllers**, **Flows**, **Apps** (the apps each controller runs, deployed by Mercury),
**Policies** (a policy in words, checked and confirmed: [SDN › Policies](sdn-policies)) and
**Responses** (what awaits you, whether a person confirms each response or AUTO acts, the loop
and the detection rules).

The connections are the network's own, set in Settings › Integrations' SDN controllers card
([Settings](settings#sdn-controllers)): a network never takes Default's controllers. With none
set, the sentence under the tabs says so, "No SDN controller is connected to this network. Add
one in Settings › Integrations.", with the link, and nothing else is drawn.

## How it is read {#read}

Mercury's SDN reader reads each network's controllers every 30 seconds, and the page is drawn
from what it kept, never by asking a controller while you look; it redraws by itself when a
read finishes. While a card you opened in place is on the page (a response's or a flow's
preview, its result or refusal, the flow editor), or you are typing (a dismissal's reason), the
redraw waits: the card says **Paused while you review this: newer data is waiting.** with
**Show it now**, which closes the card and redraws (nothing is sent); a typed field's redraw
happens when you send or empty it. The rest of the list still draws while the card waits: on
Responses, an incident that arrives out of sight meanwhile is counted at the top of the window,
**1 new incident · Show**, and Show brings it into view. When Mercury refuses one of the page's controls (Classify,
a dismissal, Turn AUTO on or off, the loop's Start or Stop), the refusal is drawn under that
control ("Not saved: " and why), and the page keeps redrawing by itself; its next redraw shows
the state that refused it.

**When the page is not current.** A page that is live is redrawn at every read, so every 30
seconds at least. If no redraw has reached the page within 90 seconds of when it was drawn (the
reader's promise: three of its reads), or the page's live connection has stopped, gone silent
or could not connect, an amber note under the tabs says so: **Last updated** with the drawing's
age (its UTC time on hover), why ("no update has arrived in the 90 s it promises", or "live
updates stopped"), "so this page may be out of date", and **Reload**, which loads the tab again
as it is now (Flows keeps its filter). A frozen page is never shown as current; while the page
is current the note is not there. While a card you opened in place holds the redraw, the note
offers no Reload, because a reload would close that card: it says "a reload would close the
card open below. Send or close it first.", or "newer data is waiting, held for the card open
below" when a redraw already arrived; once the card is sent or closed, the page redraws or
Reload is offered. Each time the note appears, the page records the stall on History (**Page
stalls**: the page, its tab, its live connection's state and Mercury's view of it), so why a
page stopped updating can be read afterwards; you need not catch it as it happens.

For each connection the reader asks its driver for the controller's switches;
for each switch, its flow table, its port counters twice a second apart, what the switch says
it is (its own name, the one Mininet gives it), and its meters and meter features where the
driver reads meters. It then decides whose each flow is, by its cookie (see
[Flows](#flows)). A controller that does not answer keeps what it last read, drawn with that
read's time. A connection saved a moment ago is drawn at once as **not read yet**.

Where the driver reads topology (**read topology** among a card's capabilities), the reader also
asks the controller for its topology: its switches with their ports, the links it discovered
between them, and the hosts it learned. That read draws the switches, their links and hosts on
[Topology](topology#controller), with the controller's own symbol, and puts the hosts in the
endpoint layer. Ryu serves it only with `ryu.app.rest_topology` loaded and `--observe-links`
given; without the application, its topology is said as "the topology app is not running",
and the rest of the controller is read as before. A topology that cannot be read keeps its last
read, with that read's time.

The 30 seconds come from the lab's controller application, which removes an idle flow after 30
seconds: a read every 30 seconds sees each flow at least once.

## Controllers {#controllers}

- **The summary**: how many controllers, how many connected and not answering, how many
  switches, and how old the read is (its time on hover).
- **A card per connection**, its state beside its name: **connected**, **partly read** (some of
  its switches could not be read whole, each named), **not answering**, **driver not built** or
  **not read yet**. A connected card lists:
  - **Driver**, and its status (built; later; unmaintained);
  - **Northbound**, the URL Mercury reads, and whether TLS is used and verified;
  - **Southbound**, where its switches connect: informational, never dialled;
  - **Version**, or "not reported" with why (Ryu's `ofctl_rest` reports none);
  - **Host clock**: the time its answers carry against Mercury's, "agrees with Mercury's" or by
    how much it is ahead or behind, with both times; "not known" when its answers carry none.
    From 5 seconds Needs attention has a warning row, since a controller with a wrong clock
    stamps its logs and files wrongly and its HTTPS lookups can fail. The row says whether NTP
    sets Mercury's own host, so you know which of the two to correct, and it clears at the
    first read that finds them agreeing. A controller host managed in Mercury shows its own
    NTP state on Show commands: `timedatectl status --no-pager`;
  - **Cluster role**: not reported; no driver built yet reads one;
  - **Switches**: how many are connected, each a link to its flows on Flows, by its NetBox
    name, else the description it gives of itself (never "None"), its datapath id on hover and
    shown only where nothing names it; they are discovered through the controller and not adopted as devices.
    Past twelve the card names twelve and links **all N on SDN › Switches**, where every switch
    of the network is counted by state, searched and filtered;
  - **Can**: what the driver declares (read flows, port statistics and meters; write flows and
    meters; delete flows), and what it does not offer (Ryu's reads no topology);
  - **Controller's own flows**: the cookies the connection declares as its application's;
  - **Last read**: when, and what (flows, port statistics and meters of N switches, how many
    failed).
- **Not answering** says since when, what failed and how many reads in a row, and that its
  switches' flows are as last read. **Needs attention has a red row for the network too**, so
  you need not have this tab open: one per network, naming each controller not answering, its
  URL, the failure, since when and how many reads in a row, and the read its switches are drawn
  from; while it lasts the closed loop finds no threat on those switches. Its action is to
  check the controller answers, read its error here, and correct its connection in Settings if
  it moved. It clears at the first read that finds every controller named answering (the
  reader reads every 30 seconds). A network with no controller set has no such row.
- **Test connection** asks the controller now, with what is saved, and answers in place:
  "Answered: N switches connected" or "Couldn't connect: <the reason>" (see
  [Test connection](#test-connection)).
- **Edit connection** opens Settings › Integrations, where the connection is changed.

## Test connection {#test-connection}

**Test connection** on a controller's card, or on its row in Settings, asks that controller
now through its driver, with what is saved, its stored credential among it. It reads the
switch list and the version, and answers beside the button. It changes nothing: the card's
state stays the reader's last read until its next one. A failure is said in the driver's
words: a refused credential, a controller that did not answer within its timeout, an address
nothing listens on.

## Flows {#flows}

Each switch's flow table, Mercury's expected flows beside what is installed.

- **The summary**, for every switch whatever you filter: how many switches and flows, how many
  are Mercury's, how many the controller's own, how many external (a declared external flow
  owner's, drawn **external: <owner>** with no **Remove…**:
  [Declared external flow owners](sdn-flows#external)), how many unauthorised,
  how many of Mercury's are missing, and how many meters, with the controllers read and the
  read's age. A declared owner NetBox holds that was refused is said above the switches, with
  why.
- **The granularity note**, once per switch where it limits what can be seen: a switch whose
  flows match only Ethernet fields and the switch port (L2), or IP addresses and no transport
  port (L3), cannot show a port scan as distinct destination ports; a port's high packet rate
  there is **High packet rate**, at lower confidence, watched and never called a scan.
- **Analyse this network**, above the filter (an AI control): one recorded, capped AI call that
  reports what is abnormal in the network's latest collected snapshot, each finding with its
  severity, why and the evidence ids it cites, checked against the snapshot before it is shown
  (a finding citing nothing the snapshot holds is dropped, and the card says how many were).
  Beside it, the snapshot's size and time, the model and about what a call costs, and
  **Collect now**, which reads the switches again as a job; a snapshot more than an hour old is
  said, with how old, and **Collect now** asked for first. Under them, the latest snapshot's
  id as text with **Copy**, when it was collected and what it holds, and **Kept
  snapshots**, which lists every snapshot kept when you open it: its id, time, switches,
  flows and whether its seal holds ([Collect now](sdn-analyse#collect)). **Planted issues** is the sheet
  that compares the findings with problems you planted, each **found** or **missed** with your
  why, or **planted after this analysis** (neither, and outside the counts) when it was
  planted after the analysis was made. Each row's **Edit…** corrects its name and evidence
  (**Save changes**), and **Remove…** takes it off the sheet (**Remove from the sheet**),
  keeping its record; **Changes to the sheet** lists who changed what, and when. **Download
  the sheet** gives it as Markdown or CSV. Under the findings, **Check this answer again**
  makes no AI call: it reads the call's recorded answer again and checks it against the same
  snapshot, draws that result under the first one, and marks the sheet from it, saying so
  ([Check this answer again](sdn-analyse#recheck)). How it works: [Analyse this
  network](sdn-analyse).
- **Analyse with the trace tool**, its own card under those two (an AI control): the same
  question about the same snapshot, the model first asking Mercury for up to three reads (a
  packet trace through the flow tables, a switch's flows, its ports, a link's state), each
  checked and answered from the snapshot alone, then answering. Under its findings, **Tool
  calls** lists each read with what it returned; when both have answered the same snapshot, a
  table compares their findings, found, missed, false positives, calls and cost. Its own
  **Check this answer again** does the same for its answer, with no AI call. **Prompts**,
  beside the button, is the prompts in use or a candidate (for example candidate v6, whose
  traces list carries each read ready to ask), asked for that press only, so a candidate can be
  measured live before it is adopted; the answer names the prompts it was asked with. How it
  works: [Analyse with the trace tool](sdn-analyse-tools).
- **Trace a packet…**, beside the filter, opens Map › Path… on this network with the Flow
  tables layer chosen and its form open: the trace has one home ([A flow-table
  trace](sdn-trace)).
- **The filter**: words matched against the switch, a flow's match, its actions or its cookie;
  **Show** applies it. **Hide the controller's own flows** is ticked by default.
- **The switches**, folded, one row each: its datapath id, its own name, its controller, and
  what is wrong (unauthorised flows, Mercury's flows not as recorded or missing, a switch not
  read whole, a controller not answering) or **as expected**. A switch with something wrong is
  open; the rest open on a click, and stay open when the page redraws.
- **A switch's flows**: owner, priority, match, actions, packets, timeouts (a hard timeout
  with the seconds it has left) and cookie, what is wrong first.
- **Whose a flow is**, decided by its cookie, in code (no AI):
  - **Mercury's**: its cookie is in Mercury's range and recorded for this connection, and the
    switch, table, priority, match and actions are the record's; **Mercury's, not as
    recorded** names each difference;
  - **the controller's own**: its cookie is one the connection declares as its application's;
  - **unauthorised**: anything else, named with why (an unknown cookie; Mercury's range with no
    record; a record withdrawn; another connection's record). It is drawn red, with
    **Remove…** ([Add, edit and remove a flow](#flow-operations)).
  - **Mercury's, missing**: recorded and not installed. A flow of Mercury's whose hard
    timeout, as set, has passed was removed by the switch as asked: nothing to do, so it is
    no row; one line under the switch counts them, and Mercury's flow-intent records keep
    each.
- **Not in force**, at the top of a switch: a response whose flows or meter the switch no
  longer holds while its hard timeout has time left, as after a switch restart. The line names
  the response, what is missing, and the time left. **Re-apply…** previews putting back
  exactly what is missing, for the time its hard timeout has left; nothing is sent until you
  confirm. The same response is a row on Needs attention until the reader finds it installed
  again, its hard timeout passes, or a newer response answers the same threat on that switch.
  How it works: [Re-apply a lost response](sdn-flows#reapply).
- **Answered**, in the same place: a lost response whose threat a newer response of Mercury's
  already answers on that switch (its detection fired again and was answered as new). The line
  names the lost response and what is missing, then the newer response (its id and, when it
  differs, its operation; its action and source; and the time it is in force until), and says
  there is nothing to re-apply: there is no Re-apply…. It is judged as Needs attention judges
  it, from the same SDN read the page draws: the same rule, the same switch, the same source or
  the same detection, and every flow and the meter of the newer response in place as last
  read. A newer response for another source, rule or switch, one not in force itself, or a
  controller that has not answered since (its read is then carried, so nothing on it is known
  to be in force) leaves the line **Not in force** with Re-apply…. A page drawn before the newer
  response was applied still shows Re-apply… until it redraws; pressed, it is refused, naming
  that response, and nothing is sent.
- **Meters**: each switch's meters (the switch by name, the meter's id, its rate and what happens above it, the packets
  counted in that band) and whose each is, by the flows that use it; and on how many switches
  meters are supported, from each switch's meter features. A meter Mercury added (a policy's or
  a response's) is removed by Mercury within about 30 seconds of its flows' expiry, whether or
  not the loop is running. One still on a switch with no flow using it reads **Mercury's, no
  flow uses it**, with **Remove…**: its preview reads the switch again and names the one meter
  delete (refused if a flow points at the meter by then), you confirm it by its hash, and
  verify reads the meter back gone.

## Add, edit and remove a flow {#flow-operations}

Each switch on Flows has **Add flow…**; each flow has **Remove…**, and each of Mercury's flows
**Edit…**. Each opens its form in place:

- **Add**: the table, the priority, the idle and hard timeouts, the match as `field=value` pairs
  (OpenFlow 1.3's names: `in_port`, `eth_type`, `ipv4_src`, `ipv6_dst`, `ip_proto`, `tcp_dst`…)
  and the actions (`drop`, or `output:<port>`, `meter:<id>`, `group:<id>`, `goto_table:<id>`,
  `set_field:<field>=<value>`). Mercury sets the cookie.
- **Edit**: the same form for one of Mercury's flows. New actions change it in place; a new
  match, priority or timeout is a remove and an add as one action, and the preview says so.
- **Remove**: the flow named by its table, priority, match and cookie, removed by delete-strict.

**Preview** reads the switch now and draws the card: what it does, exactly these requests, what
will not happen, any warning (the table-miss flow, a flow of the controller's own), and Verify.
**Send** confirms it, bound to the requests' hash; the result replaces the card: **Done,
verified**, or **Rolled back** naming the check that failed. A match missing a field it needs is
refused at the preview, naming both. How each step works:
[Change an SDN switch's flows](sdn-flows).

## Apps {#apps}

The apps the network's controller runs (Ryu apps such as `of_versions`, `switch_quirks` and
`dns_blacklist`), deployed by Mercury from the network's code repository. Each deploy restarts
the controller, so every switch drops and reconnects. How a deploy works, step by step:
[Deploy apps to an SDN controller](controller-app-deploy).

- **Hosts found** comes first, on a network whose devices are NetBox's and that has a controller:
  the end hosts the network shows, compared every five minutes with the end hosts NetBox holds.
  It leads with how many are not in NetBox; its groups (New, Moved, Conflicts with NetBox, Can't
  place, Not seen lately, Already in NetBox, Left out) open one by one, and the search box finds
  a host by its name, maker, MAC, address or switch. **Add <N hosts> to NetBox…** previews each host
  with its name, which you can change or untick, and what it becomes; **Add <N hosts> to NetBox**
  writes exactly that as you, bound to the preview. **Update its cable…** beside a moved host
  moves its cable in NetBox to the port it is seen on. Nothing is sent to a switch, a controller
  or a host. Step by step: [Add the hosts found to NetBox](hosts-found).
- **The NSOT export card** comes next: the committed export the tab reads its controller hosts
  and every deploy's expected switches and links from (its hash, its commit, who and when,
  NetBox's version and what it holds), or that none is committed, so no controller host is
  listed until one is (said once, by this card; an export that can't be read is said in red
  under the cards, naming why). On a network whose devices are its own list rather than
  NetBox's, the card says so once and offers no export. **Export from NetBox…**
  reads NetBox now and opens the preview in the card's place: the export's hash beside the
  committed one and what changes, by kind; **Commit the export** commits it as you, bound to
  that hash. Step by step: [Commit a network's NSOT export](nsot-export).
- **Add an app as a Draft…** comes next: choose an app's folder (its `manifest.yml` at its
  top, the folder's name the app's), and Mercury previews the one commit that adds it as
  `apps/<name>/` to the network's code repository: the branch's commit it goes on top of, each
  file with its size and hash, the message and you as its author. **Add <name> as a Draft**
  commits and pushes it as you, bound to that preview, then fetches the repository, so the new
  version is listed as a Draft with **Run its tests** and **Review and publish…**. It only ever
  adds a new folder, and only to a code repository at a local path: an https location, or a
  folder already in the repository, is refused naming why. Step by step: [Add an app to the code
  repository as a Draft](draft-write).
- **DHCP steering** (on a network whose devices are NetBox's) names the DHCP server as the
  committed NSOT export holds it (the router carrying the NetBox Service `dhcp`, its address,
  its MAC and the switch port it is on, and whether the NSOT's protected dhcp classes name this
  feature as their owner), what the flows do (each host's DHCP broadcast unicast to the
  server's MAC from the edge port it enters, a server reply dropped on every port but the
  server's), that **DHCPv6 (UDP 546 and 547) is not steered: it floods as before**, and the
  requests steered and replies dropped, counted from the SDN reader's last read of the flows.
  **Edit settings…** chooses every edge switch or some; **Preview steering…** compiles the
  flows and reads each switch's table, listing every request with its REST body; **Steer DHCP
  on <N switches>** sends them as you, bound to that preview. While steering can't be
  compiled (no committed NSOT export, one that can't be read, or one that does not compile),
  the card says why and what to do, and **Preview steering…** is greyed with that reason until
  it compiles. **Remove steering…** previews
  removing exactly the flows it recorded, and **Remove <N steering flows>** removes them. Step by
  step: [Steer DHCP to the network's server](dhcp-steering).
- **No app version can be listed** says why (no code repository set, not fetched yet, or the
  setting changed since the last fetch), with **Open the code repository's card**, where its
  location is set and **Fetch now** registers each app folder at the fetched commit (see
  [A network's code repository](code-repository)). App folders a fetch could not register are
  named with why.
- **The controller card** leads: its name and whether it runs **Mercury's record** (the last
  deploy whose outcome left it running a request Mercury recorded), **differs from Mercury's
  record**, or **can't tell** (its unit's command line could not be read; never drawn as
  matching). Under it: the unit and where it listens (NetBox's `openflow` Service), the
  **Last deploy** with its outcome, who and when, and **its receipt**; what a miss **rolls
  back to** (what it runs by Mercury's record, or with none the drop-in before, which the apply
  script keeps); the host, with **Open its device page**.
- **Preview a deploy…** reads the controller now and opens the plan of the set it runs by
  Mercury's record (with nothing changed, a plan that changes nothing, and its redeploy). It is
  disabled, its reason on hover, while Mercury holds no record for it: choose an app's version
  on its page first.
- **Drift**: when what systemd holds for the unit differs from Mercury's record, the card draws
  a table naming each side (each app's version, the User, the drop-in) and **Preview the
  redeploy…**. It reads what systemd holds, not the running process's own command line, so a
  unit changed and not yet restarted reads as changed. To keep what the controller runs
  instead, deploy that version from its app's page: the deploy makes it the record. The host
  is read by a deploy's preview, and by {{product}} itself when something could have changed
  it: a deploy recorded since, the controller's connection or an app's /health changing on the
  SDN reader (a restart shows there first), or a last read 6 hours old (a unit edited and not
  restarted changes nothing a controller answers). A controller that differs is a Needs
  attention row (see [Needs attention](needs-attention)), cleared by the next read that finds
  the record, or by a deploy.
- **The apps** are grouped by what to do: **/health failing**, **Differs from Mercury's
  record**, **A newer Published version**, **Running as recorded**, and **Registered, not in
  the set**. Each row names the version running and its place in the load order, the newest
  Published version and its reviewer (a newer Draft beside it), the OpenFlow versions it
  declares and its /health as last read: the SDN reader reads each app Mercury deployed every
  30 s, and the read's time, and since when it has not been OK, are on hover. Under it, **What
  it says** opens everything else the app's /health answered (a switch that cannot match a
  field, a default it replaced, its counters), each field masked and cut past 300 characters,
  saying how much. A row opens its app's page.
- **An app's page** lists its versions as registered (each pinned by commit and content
  hash): a **Published** one by its reviewer, a **Draft** with why it is never offered (it
  deploys only in the container harness), a **Retired** one kept for audit. Choosing a version
  enables "Preview deploying <version>…", the plan of the record's set with that one change;
  the version the controller runs is disabled, its reason on hover. Beside it: what the chosen
  version's manifest declares (controllers, OpenFlow versions, what it requires, its REST
  endpoints with the /health the post-check reads, the flows it owns, its egress, its config).
- **A receipt** (from **its receipt**, History, or a result's **Open the receipt**): who
  confirmed it and how they were verified, the plan's hash, the request and the one before, the
  files, the drop-in's before and after, the window, the apply script's outcome, the
  post-check, **Download the receipt (JSON)** and **Open the controller** (the controller's
  card). Every text is masked as History masks.
- **Not drawn yet**, each a registered gap: a controller's **Read again** (the card draws the
  newest preview's reads of the host), the code repository's **Fetch now** on this tab (it is
  on the code repository's card in Settings; where each fact comes from:
  [Deploy apps to an SDN controller](controller-app-deploy#sources)), Publish (every
  registered version is a Draft until it is published),
  **Compare** two versions and **Open the review**. A
  controller not answering inside the planned restart window its deploy declared is waited
  for, never a row. A deploy whose outcome is not
  known, or that left the controller not back as it was, is a row (see
  [Deploy apps to an SDN controller](controller-app-deploy)); so are an app failing its
  /health, a switch a controller no longer lists, and a link down whose reroute is not
  verified ([Needs attention](needs-attention)).

## Responses {#responses}

What to act on first: **N awaiting approval**, how many incidents and on how many switches, the
mode and whether the loop is running.

- **Incidents awaiting a person**: one attack is one incident however many switches see it (a
  scan crosses every switch on the source's path, and each switch's rule fires). Detections of
  the same rule and source (IPv4, IPv6 or MAC, in any spelling) within the rule's own window
  (the scan's 60 seconds, the flood's 30, as set in the rules below) are one incident, with one
  AI classification and one response, proposed at the **ingress switch**: the switch where the
  controller's topology lists the source's host port, since a response where the source enters
  holds it off from every switch behind it. The others are **seen also**. An unauthorised flow
  is one flow on one switch, so each is its own incident. How it works:
  [Incidents](sdn-flows#incidents). The incidents are a compact table, most severe first
  (critical, high, not classified, medium, low, no threat), then the longest waiting: its
  severity, rule, source, how many switches saw it, its age, the AI's verdict and the action
  proposed at a switch. The severity counts above it filter the table, and the search finds an
  incident by its rule, source, any of its switches or its action; a filtered table says
  **Showing N of M** with **Show all**, and past 50 rows it says how many more a filter would
  show. **Click a row to open it**; everything you do there acts on that incident only, and
  nothing confirms or dismisses several incidents at once.
- **Watching: High packet rate**, above the incidents: a port receiving at least the High
  packet rate threshold (100 packets a second by default) on a switch whose flows name no
  transport ports. A rate alone cannot tell a scan from a flood's first seconds or other heavy
  traffic, so it is not called either: nothing is proposed and no AI call is made. Its row
  reads **Watching**, with **not asked** and **nothing yet: yours to rate-limit (open it)** where
  you may (**nothing: a rate alone names no threat** where you may not); opened,
  it says **Why it is not called a scan or a flood** and **What happens next**. Mercury closes
  it itself: when the flood rule fires for the same port or source, it joins that incident,
  whose row then reads **Flood · began as High packet rate** and says since when; when the
  rate falls below the threshold, it ends as "ended, never more than a rate"; and when the loop
  stops (by itself, by **Stop** or at the app's restart) it closes, its log saying so, since
  nothing watches it once the loop is stopped (a rate still firing opens a new row at the next
  start). The same source on several switches is one row. You may dismiss it with a reason, or press **Rate-limit this
  source…** to make it an incident awaiting you, answered as the scan rule's; AUTO never acts
  on it. It also watches what the
  flood rule holds but does not call a flood:
  - **a TCP transfer**, its data with its ACKs returning;
  - **one large-packet stream**, whose packets average more than the flood's size (200 B by
    default, `sdn_flood_max_mean_bytes`).

  A flood is a high packet rate of small packets. **A large-packet flood is left to you:** its
  row says so, and nothing is proposed by itself.

  **Rate-limit this source…** on that row makes the stream an incident awaiting you:
  - **What it proposes:** the flood rule's rate limit on the stream's source, at the
    catalogue's defaults (1,000 kbit/s, a burst of 100, the network's hard timeout). Its why
    names you, and its evidence is the watched detection's.
  - **What pressing it does:** it sends nothing and asks no AI. The watching row closes as
    proposed by a person, and the new incident opens.
  - **From there:** you preview the rate limit (its rate, unit, burst and timeout are yours to
    change), confirm it by its hash, and it is applied, verified and recorded as any response
    is.
  - **When it is disabled:** it is checked as the Flood rule's response under the network's
    response policy, since the stream is what the flood rule held. Where the policy does not
    allow `rate_limit_source` for floods, or the stream names no source to act on (a link
    port), the control is drawn disabled and says why.

  A rate answered as the scan rule's is limited in **packets a second** (20 a second, a burst
  of 10, by default): a scan's packets are about 60 bytes, so a cap in kbit/s does not slow
  it, and one is refused for it. A large-packet stream's rate limit stays in kbit/s.

  **Watch its ports…** on a High packet rate row (a switch whose flows name no transport
  ports, so no scan can be counted), or on a flood incident of small packets from one source,
  previews Mercury's **tripwire** for the source. A scan over 50 packets a second meets the
  flood rule after its 30 s hold, so by the time you open it, its watching row has usually
  joined a flood incident: the control is there too. An incident a watching row joined
  ("began as High packet rate") keeps the watch's control even where the flood itself names
  no one source (a transit switch's), and previews the tripwire for the watch's source; one
  attack of several large-packet sources on a host offers none.
  - **What it writes:** one flow per TCP port a port scan touches (21, 22, 23, 25, 80, 110,
    135, 139, 143, 443, 445, 993, 995, 3306, 3389 and 8080; 53 is left out), each from the
    source to the subnet NetBox records it in, going on by the switch's own goto to its later
    table, so where the traffic goes is unchanged. They go on the source's own switch, where
    the controller's topology lists its host (else the switch that saw it, said). Each sits
    one priority above the switch's own flows it meets, so any response Mercury sends later is
    above it. Each stays two
    minutes (its hard timeout). One set per source at a time.
  - **What it tells:** a source whose traffic touches six or more of its ports is called a
    **scan**, of high confidence, and answered as any scan is; ordinary traffic touches one or
    two. A scan beyond that subnet is not watched.
  - **The scan wins over the flood:** a flood incident awaiting you for the same source joins
    the scan's incident (seen also there), and a flood seen afterwards, within the scan's
    window (60 s by default) of its last sighting, joins it too, so the
    traffic is answered once, as a scan, in packets a second. A flood whose response you
    already sent is left as it is; with its meter in force, a tripwire for that source is
    refused, since Mercury's own response already holds its traffic.
  - **From there:** it is SDN › Flows' preview of a flow change: the exact sixteen requests
    and their hash; **Send** applies them holding the switch, verifies them by reading the
    table back, and records them. The tripwires are left out of the switch's coverage and of
    the scan rule's own count.
  - **When it is refused:** NetBox records no subnet for the source, or the switch's own flow
    for that traffic does not go on by a goto (a single-table switch, or one sending to the
    controller), named with the flow; a set for the source is already on the switch; or
    Mercury's own flow already drops or meters that traffic. It is drawn disabled where the row
    names no one source address. A response to the source that would sit level with a live
    tripwire is refused, naming it, until the tripwire ends.

  Large packets from two or more sources to one host are one attack on that host, and are
  called a flood. How it works: [High packet rate](sdn-flows#high-rate).
- **An incident, opened**: the detection (the rule, the source, the switch, its confidence
  and its words, an alert with its evidence pack; an unauthorised flow's words also say what it
  does, decided in code: it lifts or shadows a Mercury flow, drops, diverts, mirrors, copies
  to the controller (still delivering the traffic), forwards as the
  controller would, or has an effect the table cannot tell, naming why:
  [What an unauthorised flow does](sdn-flows#classify)), the AI's classification when there is one
  (marked AI: threat or not, its kind and severity, a severity the flow's effect raised in code
  saying so with the model's own rating and the floor's words on hover; its reasoning, what it
  recommends, the devices it names, the evidence ids it cites, and the model, cost and call),
  else who chose the
  action (the catalogue's default, chosen in code), and the action proposed from the catalogue
  with its risk and the switch it acts on. That switch, here and in the table's **Proposed**
  column, is named as NetBox names it, else as it describes itself (never Open vSwitch's
  "None"), its datapath id on hover and shown only where nothing names it. **Ingress:** names that switch and the port the
  controller lists the source's host on; when the ingress cannot be told (no source named, the
  topology not read now, no host or several ports listing the source, or the source on a switch
  that has not fired) the line reads **Proposed at:**, says why, and the switch that saw it
  first is proposed. **Source:** for a drop or a rate limit of a flood whose port's flows
  named no address, where the source came from: the
  one host the controller's topology lists on that port, named; with several hosts there, they
  are named and a **source** picker beside Preview lists exactly them (any other is refused);
  with none to act on (no host, no address to match, or the port a link to another switch),
  **No source to act on:** says why and there is no Preview; when the topology could not be read
  then, the preview looks the host up again
  ([Where a port's source comes from](sdn-flows#port-source)). The table's Source column reads
  **one of N** while you have a choice to make. **Seen also on N other switches** opens to each switch, its port, controller,
  time and detection; nothing is proposed there. **Classify** (an AI control, beside its mark) asks the model about this
  detection as you and redraws the card with its answer, its action proposed; it sends nothing
  to a switch, and is drawn disabled with the reason while AI cannot answer. How it works:
  [Classify a detection with AI](sdn-flows#classify).
  Its preview button, named for the action ("Preview the drop traffic from the source…"), builds its card as Flows' changes are (the action's parameters checked
  against the evidence: the source is the detection's, the hard timeout within the network's
  ceiling); **Send** applies it as you. Once it is applied and verified, the response keeps
  how long it took, and its row in [History](history) says it under **Response time**: from
  the detection to the proposal, from the proposal to your press, and from the detection to
  the change applied. Each other action the network's response policy allows
  for the rule has its own **Preview the <action> instead…** beside it (a rate limit's fields
  at the rule's default). A drop of the source is offered only where the protected set allows
  it, checked when the response was proposed; where it meets a class no response owns (on the
  Lab 9 fabric, the management and control-channel classes), the card says **Not offered**
  and why. A scan Mercury's tripwires confirmed is proposed as a rate limit in packets a second
  (20 a second, a burst of 10); its target's replies to the probes (from the watched subnet,
  small packets, sent to the scanner, or where nothing names their destination at a rate
  within twice the scanner's own and beginning with it) join its incident, never a flood of
  their own. Where the scanner's own traffic names the hosts it sends to and one of them is
  replying, that host is its target; another host mirroring the scan beside it is a flood of
  its own. Where the named hosts are not the ones replying (a scanner's named destinations are
  never all of them), a replying host may be the target: its incident has **no response
  proposed**. Where the scanner's traffic names none, only one such host is taken, counted
  across the pass and the floods already waiting; where two or more mirror the scan, each
  stays its own incident with **no response proposed**, since one of them is the scan's
  target and nothing says which. The card says so, on every switch that saw the host, and the
  rule's actions stay offered for you to choose; a card already waiting for such a host
  proposes nothing from then on, saying why. A host whose own traffic names the scanner says
  nothing about which host is the target. Where the loop has logged the
  threat as no longer active,
  the preview says **No longer active**, when, and that no switch has shown it since, above
  **Send**: sending is still your choice. **Dismiss with this reason** closes it, sending nothing
  (on an incident seen on several switches, **Dismiss the incident (N switches) with this
  reason**, which closes the incident with all its switches).
  An incident stays until you approve or dismiss it: when no switch shows it any longer, its row
  is marked **Inactive** and the opened incident says **Threat no longer active since** the
  collection that stopped showing it, its classification kept, and the line goes if it fires
  again. **One exception:** an incident of its own on an inter-switch link port whose flows
  name no source (a transit switch seeing a flood on its way) is closed by the loop once no
  switch shows it, its log saying so, since nothing names whose traffic it was; and when the
  flood's ingress fires after it, within the rule's window and with no other incident of its
  rule naming a source open, it joins that incident, seen also there, so one flood is one
  incident whichever switch fired first. When the AI's answer was
  refused by the check (or no classification could be made), the card says so ("AI
  classification refused: why; proposed by the catalogue default") with **The refused answer
  in History**, and the rule's catalogue default awaits you, even in AUTO.
- **Mode**: **A person confirms** each response, the default. AUTO answers only the rules a
  person approved for it, and can be practised first in a dry run
  ([Rules AUTO may answer](#auto-rules)). **Turn AUTO on** takes a reason, how many hours (at most 24) and the allowed risk (low: rate-limit and drop; medium:
  also remove a flow). While AUTO is on the card names who turned it on, why and until when;
  **Turn AUTO off** ends it at once. At its expiry a person confirms each response again, and the record says so.
  **Mercury turns AUTO off by itself** when: it has answered 5 detections within an hour and
  another fires; a source it already answered fires again, so the answer did not hold; an answer
  of its own is not verified, or is rolled back; or 3 AI classifications are refused by the check
  within an hour. The detection that did it awaits you, nothing sent. The card and
  [Needs attention](needs-attention) say when and why, and only a person turns AUTO on again.
  The network's team is told of that, and of each detection AUTO answers
  ([What SDN AUTO did](notifications#sdn-auto)).
  [History](history) has a row for each change: on, off, its expiry, and turned off by Mercury.
  AUTO never acts on a host [declared never targeted](#declared-hosts), and of the unauthorised
  flows it removes only one that **diverts** traffic
  ([What an unauthorised flow does](sdn-flows#classify)); any other awaits you, its effect named.
  **Stop self-healing everywhere…** (Settings › a network › Self-healing) is the one switch that
  stops everything Mercury does to a network unattended: while it is on, the card says **AUTO is
  suspended**, every response awaits you, and AUTO cannot be turned on until a person resumes.
  The card says the network's stage in one line: "This network is marked lab.", or that it is
  not marked (or marked pilot or production) and that AUTO is turned on only on a network marked
  lab until Mercury is cleared for production use, with a link to the stage on
  [Settings › Integrations › SDN controllers](settings#sdn-controllers). On a network not marked
  lab, **Turn AUTO on** is drawn disabled with that reason, and Mercury refuses it anyway,
  naming the network's stage and the gate. When AUTO was on and the network has since been
  marked otherwise (or its stage cannot be read), the card says **AUTO is suspended**: nothing
  runs unattended and each response awaits you; it clears when you turn AUTO off or mark the
  network lab again. Even with AUTO on, a response whose source was inferred (named from the
  controller's topology, or to be chosen among a port's hosts) awaits you, its card saying "the
  source was inferred from the topology: a person confirms it": AUTO acts only on a source the
  flows themselves name ([Where a port's source comes from](sdn-flows#port-source)). A
  response AUTO decided to apply and could not preview awaits you too, nothing sent, its card
  saying "AUTO could not preview <action>: <why>"; so does one whose preview passed and whose
  confirm was then refused before anything was sent (the policy or the connection saved in
  between, the switch gone or its table changed, the switch held by another operation), its
  card saying "AUTO could not confirm <action>: <the refusal>". Preview it again and confirm
  it, or dismiss it with a reason.
- **The loop**: **Start** runs detect, classify and respond on this network every N seconds (5 to
  600), start to start: a pass that takes longer starts the next at once, and the log says so;
  classify is an AI call only where an admin turned its background feature on for this
  network (off by default; the screen that turns it on, Settings › AI, is not built yet), and
  otherwise the log says why none was made and the catalogue's default is proposed; its log
  lists each pass's steps, newest first; **Stop** ends it after its current pass,
  and the card says who stopped it and when. **A restart of Mercury stops the loop, and it does
  not start again by itself** (a loop that resumed unattended would make AI calls and, in AUTO,
  act with no one present): the stop is recorded as **stopped by the app's restart**, with its
  last line's time, and Needs attention shows a warning for the network until you press Start
  or 24 hours pass. **Incidents awaiting you are on Needs attention too**, so you need not have
  this tab open: one row per incident, never one per switch or per detection, naming its
  network, rule, source, how many switches saw it, its severity, its age and the switch its
  response is proposed at; it is red when classified high or critical, and clears once its
  response is applied or it is dismissed. Each **High packet rate** being watched is a warning
  there too, naming its network, switch, port and source, cleared when it joins a flood, ends
  or is dismissed; it is never escalated, since nothing awaits your approval. **An incident
  left unanswered is escalated**: once
  it has awaited you for the network's **SDN: incident escalation (minutes)**
  (15 unless set on the network's Settings, Network tab), its row turns red whatever its
  classification and says "unanswered for N minutes", counted on Mercury's clock from when
  its response was proposed. It stays the one row, and clears only as above. The network's team
  is told then, once, by email or webhook, when the network's **Self-healing** tab names one
  under **Who is told** for a fix waiting for a person ([Notifications](notifications#unanswered));
  the row says who was told and when, that nothing reached them, or that nobody is told and
  why. A threshold that cannot be read is said on the row,
  which is then drawn escalated. **Open the incident** opens this tab with that incident open.
  What the log says:
  - a pass that finds nothing new says which of these it is: **network healthy: no threat
    detected** only when the collection read every switch whole and no detection is active;
    **no new threat; N still active**, naming each detection still firing; or that the
    collection was partial, or read no switch, which is never called healthy;
  - **a threat already answered** says it **fired again while mitigated by response <id>
    until <time>**: a response still in force holds its source off, so no card is raised, no AI
    call is made and nothing is sent ([how](sdn-flows#already-mitigated));
  - **an incident** seen on several switches says so in one line: the rule and source, how many
    switches, the window it was grouped within, the ingress (or why it cannot be told) and the
    switches seen also; a switch that sees an incident still awaiting you, within its window,
    **joins incident <id>**, with no AI call and nothing proposed;
  - **a response** (AUTO's, or yours when you send it) says who applied which action on which
    switch (its DPID, and the name it reports when Mercury knows one), the operation's id, and
    the resulting entries **as Verify read them back from the switch**: each flow's match,
    actions, priority, idle and hard timeouts and cookie; a rate limit's meter, its band, rate,
    unit and burst; a removed flow gone, and Mercury's flow put back. An entry Verify did not
    read back is said so, never shown from the request; a response rolled back or refused says
    that and why;
  - **where a detection's time went**: after each classified detection's response, a
    **timing** line names each stage and its seconds, in the order the pass ran them: detect
    (with its evidence pack's build), holds, incidents, queued (waiting for a free call when
    more than 10 are classified at once), classify (prepare; the gateway, with the provider's
    own count and send from the call's record and the rest, its checks, the caps and the
    record; the answer's check), waited (for slower calls and earlier responses), respond, and
    the total from detection to response, with the read before it. A pass's detections are
    classified at once, each its own call, so a slow stage is named on its own line.
- **The loop stops by itself.** **Start** takes **run for** (5, 20 or 60 minutes, 20 by
  default; a loop is never left running unattended, so an hour is the most), and the loop
  also stops after its **pass cap**, the passes its run-for holds at its interval and one
  more. While it runs, the card says **Stops by itself at** its end time (in your time zone,
  UTC on hover), after how many passes (and how many so far), or on Stop. When it stops,
  each High packet rate row it left open closes, its log saying so. When it ends itself its log says **stopped by itself**,
  naming which bound ended it and how many passes ran; start it again for another run. The
  five-minute demonstration is the 5-minute choice.
- **Link failures** ([how it works](#link-failure)): a card for each link the topology held
  that is down, with no AI call. **Verify the reroute** traces every pair of hosts that could be
  delivered over the controller's flow tables, naming the pairs it excluded and why. The card
  names each switch by its NetBox name, its datapath id on hover; **Dismiss
  with this reason** closes the card. Neither sends
  anything.
- **What each switch can do** ([the capability matrix](#capabilities)): each switch's
  OpenFlow version, tables, meters, fast-failover groups and rewrite, read from its own
  answers, and what a response does where it cannot. **Read again** reads them now.
- **What each switch shows**: what Mercury's last read of each switch lets the detection rules
  see. A port scan is seen as one only where a switch's flows name transport ports; on a switch
  whose flows name only addresses the same scan shows as a High packet rate, at lower
  confidence, and the row says **packet rate only** and since when. Each row has the switch's
  flows, its drop flows, what its flows name (the words on hover), and its busiest ports, opened
  for packets and megabits a second over the two reads; a rate that could not be measured says
  why, never 0. Switches that hide a scan come first, 20 are drawn and the rest counted, and
  **Download JSON** saves every switch's flows and rates as last read. It reads nothing itself:
  Mercury reads each network's controllers every 30 seconds whether or not the loop runs, and
  the card follows. To tell a scan apart where it is hidden, press **Watch its ports…** on the
  High packet rate row. While the loop runs and a switch has hidden scans for 10 minutes, Needs
  attention has one row for the network.
- **A detection decided in code**: where the evidence settles it, a benign detection is
  answered **no threat** with no AI call, its card marked **Code** where an AI answer is
  marked **AI**. Two shapes are decided this way:
  - **a bulk TCP transfer**: its port's data one way and its ACKs the other, at most four TCP
    sessions, and under 90% of the port's link speed where that speed was read;
  - **sessions carrying data**: the source's flows each carry a session's packets, not a scan's
    probe.

  Nothing is proposed for AUTO; the rule's default is drawn for you to dismiss.
- **The loop's log** shows one run whole, from its start, in a box that scrolls (a read whose
  controller was slow to answer says how long it took and which answer it waited for; a switch
  that answered none is asked once more in the same read, and the line says so): every pass's
  steps, newest first. **Run** chooses an earlier run, each named by its job id (the network and
  the time it started) and its start time, with its line count. **Download log** saves
  the run shown as plain text, every line oldest first under a header naming the network and the
  run and saying that people are named as recorded (by the verified identity the log keeps, not
  a display name), in a file named for the run's job id (for example, a lab's evidence of a 3-minute run). A
  run longer than 2,000 lines is drawn to its newest 2,000, and the box says how many of how
  many; the download has every line.
- **Detection rules**: each rule's threshold on this network (High packet rate's among them,
  which takes no response), the responses each rule may take (its default first), and the
  response timeouts: every response flow expires at its hard
  timeout. **The scan rule counts destination ports from one source**: a server's answers to
  its clients, each to a port of the client's own, are not counted. One source trying one TCP
  port on as many hosts, each with fewer than 5 packets, is a scan too, **a sweep of hosts**, at
  lower confidence: a monitoring server looks the same, so AUTO leaves it to a person, and you
  can [expect it](#declared-hosts). **Several sources trying that many TCP ports on one host
  between them**, each under the threshold alone, are one scan at lower confidence. It names
  them all, so you choose which one a response acts on; a response to one leaves the others
  showing. The responses are set under the table ([Response policy](#response-policy)).

Verify checks installation and counters; testing traffic between the hosts is yours.

## Link failures {#link-failure}

The **Link down** rule watches every link the controller's link discovery has listed. Each link
is checked in each pass of the loop, which reads each switch's port descriptions and the
controller's links. A link is **down** when either:

- **one of its ports reports it at once**: its link is down (the switch's LINK_DOWN bit; never
  the LIVE bit, which a working Arista port does not set), it is administratively down, it is
  no longer listed by its switch, or its switch has left the controller. Confidence high;
- **the controller stops listing it** for two passes in a row while both ports still report
  up. Confidence lower: one pass without it can be link discovery's own timing.

A switch whose port descriptions could not be read leaves its links unjudged rather than
called up or down. One link is one card, whichever end reported it.

**Mercury sends nothing for a link down.** The network's forwarding application (Lab 9's
fabric_forwarding) recomputes every path when a port goes down and rewrites its own flows, so
the response is to **verify** that reroute:

1. Mercury takes every pair of hosts the controller lists and counts only the pairs that could
   be delivered. A pair is **excluded**, never a failure, when:
   - one of its hosts sits behind a port that is down: the loop's latest pass read that host's
     own port as link down, administratively down or gone, or its switch has left the
     controller. The controller keeps listing a host it learned until it restarts, so a host
     unplugged long ago would otherwise always fail;
   - the pair was not delivered before the failure. While it runs, the loop traces each new read
     of the flow tables (every 30 seconds) and keeps the last few. When a link goes down, its
     card records the newest kept read that still listed the link. That read is from before the
     failure. If the read could not have traced the pair, the reason says why: the host was not
     listed then, or its port was down then.

   A host is known by its MAC, so a pair still counts after the controller learns another
   address for a host, and an old entry that shares a live host's address never excludes the
   live one.
2. Mercury traces the counted pairs (up to 12) through the controller's stored flow tables
   ([the trace](sdn-trace)). Each must be **delivered** on a path that leaves by neither end of
   the failed link.
3. The card's **Reroute** line then says one of:
   - **rerouted**, every counted pair delivered;
   - **not rerouted**, naming the first pair that was delivered before the failure and is not
     now, and where it ended. This needs both hosts' ports read up by the loop no more than 30
     seconds before the flow tables. If the loop is stopped, its port states are old or
     missing. A pair that fails then reads **cannot tell**, and says the ports were not read:
     the host may have been unplugged since;
   - **cannot tell**, naming what the trace could not follow, or why no pair could be counted:
     every pair excluded, or no read from before the failure kept (the loop was not running
     before it, or the card is older than this check). With no read from before the failure,
     the answer is final: nothing can make it countable later;
   - **verifying**, while the stored read is from before the failure or still lists the link.
     Mercury never judges the old tables as the new.

   The line names when the loop read the hosts' ports, or that it has not. Excluded pairs are
   counted and named with their reason at the end of the line.
4. Under it, the card names the read it judged on and its age: the stored read, or the flow
   tables read again on your press, each against the time the failure was detected.

**Each host pair traced** opens to every pair's outcome, the excluded ones with their reason. In
**AUTO**, on a network marked lab,
Mercury verifies at every pass until the answer is final. If it has not seen a reroute after
75 seconds, the card says **not rerouted** when the reroute was found not done, else **not
verified as rerouted**, and leaves it to you. Otherwise, press **Verify the reroute**. A press
on a card with no read from before the failure answers at once, reading nothing again.
Nothing was written, so nothing is rolled back.

**Your press answers at once.** The SDN reader reads the flow tables every 30 seconds. If its
stored read is from before the failure, **Verify the reroute** has the reader read them again
now and judges on that read. The button stays busy until the answer arrives, for at most 2.5
times the reader's slowest recent read. If that read fails or does not answer in time, the card
says **Couldn't read the flow tables now** and why. Its state reads **couldn't read now**, and
the stored read's answer is labelled as older than the failure. Nothing is sent to a switch.

The card closes by itself once the controller lists the link again and both its ports report
up. **Dismiss with this reason** closes it sooner; the link stays on the Alerts tab until it
returns.

**Needs attention has a row for each link down whose reroute is not verified**, so a failed
link reaches you when you are not on this tab. The row names the network, both ends (each
switch by its DPID and the port) and since when the link is down. It is amber while the reroute
is not verified yet, is being verified, or cannot be told, and red once a verify found it not
rerouted. Its action opens the link's card here, where you press **Verify the reroute**. A link
whose reroute is verified is not a row: it is down, and the fabric works around it. The row
clears when the reroute is verified, when the loop's next pass finds the link listed and both
its ports up, or when you dismiss the card. While the loop is stopped nothing judges the link,
so a link that came back stays a row until the loop runs again or you dismiss its card. If the
network's link-failure cards cannot be read, Needs attention says so in a row of its own.

## What each switch can do {#capabilities}

The matrix is read from each switch's own answers through its controller, never from its
vendor's name. The loop reads it when it starts, and **Read again** reads it now. Each switch
answers three reads: its description, its meter features and its table features. **Not read**
and **none** are different: a switch that did not answer is never shown as lacking a feature.

Each row, and each switch on **Flows**, is named as NetBox names the switch: the device whose
`openflow_datapath_id` is the switch's DPID, in the network's committed NSOT export. A switch
NetBox does not name is drawn by the description it gives of itself where it gives one (never
the placeholder `None`), else by its DPID. Flows' search still finds a switch by what it calls
itself.

- **OpenFlow**: 1.3 or later where it answers table features; 1.0 where the controller says its
  version does not support the request.
- **Tables**: how many tables its table features list.
- **Meters**: yes where it reports a meter with a DROP band, the band a rate limit uses.
- **Fast-failover groups**: yes where the switch's group features list the fast-failover
  type, with how many it can hold; none where they list other group types only, it reports no
  group features, or its OpenFlow version has no groups; not read, saying why, where it did
  not answer. Mercury reads whether a switch offers them but does not program them: a link
  failure is answered by the forwarding app's reroute, verified by the trace. A table that
  accepts group actions is said beside it.
- **Rewrite (set_field)**: whether any table lists a field it can set.
- **When it cannot** says what Mercury does instead:
  - **a rate limit on a switch with no meters is a drop of the source**, where the network's
    response policy allows a drop. Where it does not, the response waits for you, saying why;
  - **a switch whose meters were not read** keeps the rate limit, and its preview reads them,
    refusing (saying why) if it cannot;
  - **a switch whose tables match no IPv6 address** (every table's features read, none
    listing `ipv6_src` or `ipv6_dst`) refuses a flow matching one at its preview, naming the
    table: a policy between two dual-stack ends compiles an IPv6 flow beside its IPv4 one, so
    it is refused there whole, never sent as IPv4 alone. Where the tables
    were not read, nothing is said, and Verify reads the flow back as ever.

The fallback is said on the response's line in the loop's log, in either mode, and the
protected set still refuses a fallback drop that would touch a protected flow.

## Rules AUTO may answer {#auto-rules}

Under **Mode**, one row per rule (Scan, Flood, Unauthorised flow) says whether AUTO may answer it,
who approved that and why, and how a dry run's answers compared with what people did.

**First, practise: the dry run.** **Start a dry run…** takes a reason and the risk to judge at;
**Start the dry run** starts it. You still confirm each response, exactly as before. Beside each
one, on its incident and in the loop's log, Mercury writes what AUTO would have done:

- **AUTO would have sent** the action it names, at that time. Mercury previewed it as AUTO does,
  which reads the switch, and sent nothing.
- **AUTO would have left this to a person**, and why: the source was not named by the flows, the
  host is never targeted, the risk is too high, or the action could not be previewed.

Then you do what you would have done anyway. The rule's row counts it: **the same** (you sent the
action AUTO would have), **another action**, or **dismissed**. Many of the same, over enough
incidents, is the case for approving that rule; a dismissal is an answer AUTO would have sent that
should not have been. **A rule is approved only once its dry run has earned it:** at least 20
responses you answered, and in at least 95% of them you sent what AUTO would have (19 of 20).
That is the bar every AI feature in Mercury is held to. Until then **Approve the rule** is
refused, naming both figures. An approval made earlier stops counting if later answers bring the
rule under the bar: AUTO then leaves that rule to a person, saying why. A dry run sends nothing, so a network of any stage may run one, and it lasts
until **End the dry run**. It does not judge AUTO's own limits (how many answers in an hour).

**Then, approve a rule.** **Approve a rule for AUTO…** takes the rule, the highest risk AUTO may
take on it, its owner, why, and for how many days (at most 90). **Approve the rule** records it as
you. Approving sends nothing and does not turn AUTO on.

- **Turn AUTO on** is refused until a rule is approved.
- While AUTO is on, a rule with no approval awaits you, saying so. An approved one runs
  unattended at the lower of two risks: the approval's, and the one AUTO was turned on with.
- **End approval** ends it at once, and it ends by itself at its time.
- **An approval is the rule's review.** It lasts at most 90 days, so each rule is looked at again
  at least that often. **What each rule did in the last 90 days** says how many of its responses
  were put to a person, how many they confirmed or dismissed and for which reasons, how many AUTO
  answered, how many were not verified, and how many AI answers the check refused. The approval
  keeps that sentence as it stood, under the rule and in [History](history). If that record cannot
  be read, nothing is approved.
- If the approvals cannot be read, AUTO answers nothing and the card says why.

[History](history) has a row for each dry run, approval and end.

## Declared hosts {#declared-hosts}

Under **Mode**, **Declared hosts** is what people have told Mercury about this network's hosts.
Its line counts each kind, and each row says who declared it, when, why, and until when.

**Never targeted.** Some hosts must never be cut off by an automatic answer: a DNS server, a
gateway, a monitoring station. **Never target a host…** takes an address or a prefix (IPv4 or
IPv6) and a reason; **Never target it** declares it.

- **AUTO answers nothing from such a host.** Its detection awaits you, and its line in the loop's
  log says why.
- **You still may.** The preview says **Never targeted**, by whom and why, and asks **Why answer
  it anyway**. Without a reason nothing is sent; with one, the reason is kept with the response
  and said in the loop's log.
- **Some are never targeted with nothing declared**, listed under the table: each device Mercury
  manages on this network, by its management address; each controller; Mercury's own host; and
  NetBox, Grafana, Prometheus, Loki, Kea, the syslog collector and the NTP servers, where the
  network's settings name them by address. One named by hostname is not looked up: declare its
  address here.
- On a network whose devices come from NetBox, a service tagged `mercury-protected` there is
  refused for every flow, whoever asks, with no override. This list is beside that one.

**Expected.** An approved scanner, a nightly backup or a load test looks like an attack.
**Expect activity from a host…** takes its address or prefix, the rules it is expected under
(**Scan**, **Flood**), who owns it, why, and for how many days (at most 90, then it is declared
again); **Expect it** declares it.

- While it holds, a detection under those rules that names **only** that source is recorded and
  goes no further: no AI call, no response proposed, nothing sent. The loop's log has a line for
  each. A flood's earlier stage, **High packet rate**, is not watched either.
- A detection that names any other source, or no source, is answered as usual.
- **The moment it ends** (its time passes, or you press **End**), a detection still firing is
  answered as new.
- **It can hide a real attack from that host**, so each row says how many detections it has held
  off and when the last was. Keep it short and narrow.

**End** ends a declaration at once. [History](history) has a row for each declaration and each
end. If the record cannot be read, the card says so in red, and Mercury takes the careful side:
AUTO answers nothing, a response you send asks for your reason, and nothing is expected.

## Response policy {#response-policy}

Under the detection rules, **Response policy** says, for each rule, which catalogue actions a
response to it may take on this network, and which is its default (the one proposed when a
detection fires). Where it comes from is beside its name: set on this network, inherited from
Default, or the default (every action that answers the rule: a scan's default a drop, a
flood's a rate-limit, an unauthorised flow's its removal).

- **Each rule**: its **default** (a list of the actions that answer it) and a tick for each
  other action allowed. The default is always allowed.
- **Save the response policy** checks each action answers its rule and saves it as you,
  recorded in the network's settings record with the policy before and after; the rules redraw
  with it. It is refused, beside the button, naming why: an action that does not answer its
  rule, or the policy changed by someone else since the page drew it (look again).
- **What it changes**: the loop proposes the rule's default; Classify sends the model only the
  actions this network allows for the rule, and an answer naming another is refused (the
  card says "AI classification refused: … outside the network's response policy …") and the
  default awaits you, even in AUTO; a preview or a confirm of an action outside it is refused,
  naming the action, the rule and what is allowed.
- **A policy that cannot be read** is said in red under the table: no response action is
  allowed and nothing is sent to AI until it is set again here.

## At phone width {#phone}

Each tab stacks: the summary, then the cards. A flow row becomes a block, each value under its
column's name; tables scroll inside their box, never the page.
