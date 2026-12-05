# Changelog

## [0.11.0](https://github.com/fayers-ai/memory/compare/v0.10.0...v0.11.0) (2026-12-05)


### ⚠ BREAKING CHANGES

* **relations:** link entities across project scopes ([#374](https://github.com/fayers-ai/memory/issues/374))
* **dream:** ask about stale planned tasks instead of archiving them ([#371](https://github.com/fayers-ai/memory/issues/371))
* remove the old-path fallbacks ([#366](https://github.com/fayers-ai/memory/issues/366))

### Features

* **capture:** distill queued turns into observations in an idle dream tier ([#387](https://github.com/fayers-ai/memory/issues/387)) ([9a3a61d](https://github.com/fayers-ai/memory/commit/9a3a61df89d5cf19b80d3ca3206d49961a56fa56))
* **capture:** queue finished conversation turns on the server ([#383](https://github.com/fayers-ai/memory/issues/383)) ([ac4391a](https://github.com/fayers-ai/memory/commit/ac4391a4230a26d825cf84a87d6a51dedd0c2cd0))
* **capture:** send each finished turn to the capture queue from the Stop hook ([#385](https://github.com/fayers-ai/memory/issues/385)) ([5ac4375](https://github.com/fayers-ai/memory/commit/5ac4375729e47ee767a1934fbe377234f5feef5e))
* **dream:** ask about stale planned tasks instead of archiving them ([#371](https://github.com/fayers-ai/memory/issues/371)) ([932bff8](https://github.com/fayers-ai/memory/commit/932bff80648998239e8de77a2499616929fc8eeb))
* **dream:** run a heavy dream on a terminal as an interactive agent session ([#362](https://github.com/fayers-ai/memory/issues/362)) ([da4e005](https://github.com/fayers-ai/memory/commit/da4e0050e4a7520cd6d2fb0e5aedf3eb43f2a757))
* **eval:** compare bm25 column weights on public BEIR datasets ([#382](https://github.com/fayers-ai/memory/issues/382)) ([9449e69](https://github.com/fayers-ai/memory/commit/9449e6986eb63c8f0e49b74491618d04bbd03a56))
* **eval:** take ranker specs and report search latency in the BEIR bench ([#388](https://github.com/fayers-ai/memory/issues/388)) ([da82f41](https://github.com/fayers-ai/memory/commit/da82f41754bbf8e1c09ba7d1a6673d9d360821d7))
* **hooks:** note when a tool call's path belongs to another registered project ([#378](https://github.com/fayers-ai/memory/issues/378)) ([81c8ac7](https://github.com/fayers-ai/memory/commit/81c8ac7200a99ef4417e44c5d41bd52bf463d745))
* let entities link to issues and PRs ([#372](https://github.com/fayers-ai/memory/issues/372)) ([fd775df](https://github.com/fayers-ai/memory/commit/fd775dfac259d268249957f83d161ae2b389bda8))
* **relations:** link entities across project scopes ([#374](https://github.com/fayers-ai/memory/issues/374)) ([436f066](https://github.com/fayers-ai/memory/commit/436f06652d55fd0224790512a3dcc92877440254))
* **search:** decay entities that name a path, URL, flag or env var faster ([#373](https://github.com/fayers-ai/memory/issues/373)) ([d27b9e5](https://github.com/fayers-ai/memory/commit/d27b9e5d23703e3e826556f3067f4f955a20c392))
* **semantic:** blend dense ranking into search ([#392](https://github.com/fayers-ai/memory/issues/392)) ([255997b](https://github.com/fayers-ai/memory/commit/255997beeff4d1ffa2f73d86251ac5cb111dcd50))
* **semantic:** embed entities locally and add a dense bench ranker ([#391](https://github.com/fayers-ai/memory/issues/391)) ([f91d92d](https://github.com/fayers-ai/memory/commit/f91d92dd5c2e777656e0d672f93de8f05c8d01b8))
* **startup:** list next task links and skip waiting links in the stale review ([#377](https://github.com/fayers-ai/memory/issues/377)) ([ef89843](https://github.com/fayers-ai/memory/commit/ef898439be82dc3914b126d7f96f2340b43ffd11))
* **visualise:** bundle d3 from npm ([#396](https://github.com/fayers-ai/memory/issues/396)) ([6eba772](https://github.com/fayers-ai/memory/commit/6eba7726b63c8a3a365cb3b35e703c79bc932ccb))
* **visualise:** redesign the page around search, facets and an ego graph ([#376](https://github.com/fayers-ai/memory/issues/376)) ([bdf1a87](https://github.com/fayers-ai/memory/commit/bdf1a8768f9fd7737d9081e84d31073c5e63010c))


### Bug Fixes

* **cli:** stop restart waiting on a sudo password prompt ([#361](https://github.com/fayers-ai/memory/issues/361)) ([993c261](https://github.com/fayers-ai/memory/commit/993c261d4b337cb3ce90c79bc560f3150613c5b3))
* **dream:** ask before changing memory and handle bad release tokens and old servers ([#367](https://github.com/fayers-ai/memory/issues/367)) ([0115ece](https://github.com/fayers-ai/memory/commit/0115ece0fb02fc8ffcfc30891a4e458ad5ea3417))
* **dream:** keep spawn metric keys required ([#403](https://github.com/fayers-ai/memory/issues/403)) ([8330bac](https://github.com/fayers-ai/memory/commit/8330bacdde59dd0d5f606a7644c716afa87f7341))
* **visualise:** keep the search icon clear of the placeholder ([#394](https://github.com/fayers-ai/memory/issues/394)) ([c858796](https://github.com/fayers-ai/memory/commit/c85879670660268d1fe34a4d4dfd172d530c8636))
* **visualise:** lay out the map unseen so its zoom stops jumping on load ([#393](https://github.com/fayers-ai/memory/issues/393)) ([c6141e8](https://github.com/fayers-ai/memory/commit/c6141e895fcbce72c78b289973c9bde27ac5d035))


### Performance Improvements

* **just:** run checks at low priority ([#380](https://github.com/fayers-ai/memory/issues/380)) ([41ebcf0](https://github.com/fayers-ai/memory/commit/41ebcf0a3abaa4b7ab1d2c27d0a778c2551aa67f))


### Miscellaneous Chores

* add biome lint, ascii-code and file-length checks ([#404](https://github.com/fayers-ai/memory/issues/404)) ([58659bc](https://github.com/fayers-ai/memory/commit/58659bcef9f4b3e170e0a3e8ccada578463690ad))
* add dead-code, duplicate, complexity and unused-code checks ([#402](https://github.com/fayers-ai/memory/issues/402)) ([46a3b2f](https://github.com/fayers-ai/memory/commit/46a3b2fe5f38cc4937ec6c0a7284478149babc83))
* **deps:** update all non-major dependencies ([#386](https://github.com/fayers-ai/memory/issues/386)) ([805e2cf](https://github.com/fayers-ai/memory/commit/805e2cf4996fb79905549ecef585b084c14d29c4))


### Code Refactoring

* remove the old-path fallbacks ([#366](https://github.com/fayers-ai/memory/issues/366)) ([3df36d9](https://github.com/fayers-ai/memory/commit/3df36d9ecfe9dd3aab9971bfcc6e794488020a8f))

## [0.10.0](https://github.com/fayers-ai/memory/compare/v0.9.1...v0.10.0) (2026-12-04)


### Features

#### config

* export the config file and settings schema to llm-prompts ([#360](https://github.com/fayers-ai/memory/issues/360)) ([24c55df](https://github.com/fayers-ai/memory/commit/24c55df33fb8c05f40356ee5a4c0dbe07f889641))

#### dream

* follow a command line dream's agent session until it ends ([#358](https://github.com/fayers-ai/memory/issues/358)) ([fb54f5f](https://github.com/fayers-ai/memory/commit/fb54f5fee52c7c95cbacd64c6d0d1c9c8aea8c29))
* resolve done tasks and archive stale planned tasks in heavy dreams ([#359](https://github.com/fayers-ai/memory/issues/359)) ([cfe237f](https://github.com/fayers-ai/memory/commit/cfe237f858b03b8158189bf7f642d3b650b9483e))

#### rules

* record a task's goal and why when it is created ([#330](https://github.com/fayers-ai/memory/issues/330)) ([029c4d3](https://github.com/fayers-ai/memory/commit/029c4d3ae73d33bbd4491df1b6029439d59b3b91))


### Bug Fixes

* reset the stop gate only on a real user prompt ([#327](https://github.com/fayers-ai/memory/issues/327)) ([921f75e](https://github.com/fayers-ai/memory/commit/921f75e780fe6fe31ff0c24adaa93fca20bff0af))

#### ci

* pass the org app secrets to the dependencies workflow ([#339](https://github.com/fayers-ai/memory/issues/339)) ([76dde49](https://github.com/fayers-ai/memory/commit/76dde49b5e59338d3465cc2aeae42facca77ae08))

#### hooks

* count a pi reader fork as narrow work ([#350](https://github.com/fayers-ai/memory/issues/350)) ([80fc4b0](https://github.com/fayers-ai/memory/commit/80fc4b00e72735fab2d4d9f1d585e43a7edfc35e))


### Performance Improvements

#### server

* gzip HTTP responses ([#347](https://github.com/fayers-ai/memory/issues/347)) ([218c639](https://github.com/fayers-ai/memory/commit/218c6399163904fb5f5c64025795a7d68e654695))


### Miscellaneous Chores

#### deps

* lock file maintenance ([#293](https://github.com/fayers-ai/memory/issues/293)) ([1b7d323](https://github.com/fayers-ai/memory/commit/1b7d32314f73afb6ad19431354a21c92ed8fd6b9))

## [0.9.1](https://github.com/fayers-ai/memory/compare/v0.9.0...v0.9.1) (2026-12-02)


### Bug Fixes

#### ci

* pass the org app secrets to release dispatch ([#336](https://github.com/fayers-ai/memory/issues/336)) ([0189e08](https://github.com/fayers-ai/memory/commit/0189e083d6c1e1af1f337acf28437bb38ed793e1))


### Miscellaneous Chores

* stop passing PROJECTS_TOKEN to the dependencies workflow ([#328](https://github.com/fayers-ai/memory/issues/328)) ([8b7d6b0](https://github.com/fayers-ai/memory/commit/8b7d6b0fbf8034d9867e2ef4ff6feb39d78ea896))
* sync shared files from ci ([#326](https://github.com/fayers-ai/memory/issues/326)) ([befa62c](https://github.com/fayers-ai/memory/commit/befa62cba8118df1c54f838be632a831d2117aab))
* sync shared files from ci ([#331](https://github.com/fayers-ai/memory/issues/331)) ([0040249](https://github.com/fayers-ai/memory/commit/004024914e280c58c9edf1a3991014528c9953ba))
* sync shared files from ci ([#334](https://github.com/fayers-ai/memory/issues/334)) ([1dc9fec](https://github.com/fayers-ai/memory/commit/1dc9fec2ad704dbda782e000408ccb0aa3b5b524))
* sync shared files from ci ([#337](https://github.com/fayers-ai/memory/issues/337)) ([e9a16fb](https://github.com/fayers-ai/memory/commit/e9a16fb5ea3f9b211c6c391c777c0aafb46097a3))
* sync shared files from llm-prompts-ci ([#323](https://github.com/fayers-ai/memory/issues/323)) ([12713c3](https://github.com/fayers-ai/memory/commit/12713c306c946f9107dbfd402cf9ca9cb82c5856))

## [0.9.0](https://github.com/alexfayers/mcp-memory/compare/v0.8.0...v0.9.0) (2026-12-01)


### ⚠ BREAKING CHANGES

* **cli:** build server and API URLs from one helper ([#311](https://github.com/alexfayers/mcp-memory/issues/311))

### Features

* move settings to a config file ([#305](https://github.com/alexfayers/mcp-memory/issues/305)) ([e75e42f](https://github.com/alexfayers/mcp-memory/commit/e75e42fd369d07ecc0c00bb749d3fb7db843c931))


### Bug Fixes

* read and write every agent config with one JSONC reader and atomic writer ([#313](https://github.com/alexfayers/mcp-memory/issues/313)) ([9a807da](https://github.com/alexfayers/mcp-memory/commit/9a807dac9802255776917ea31d749f1f94c9b16a))

#### cli

* build server and API URLs from one helper ([#311](https://github.com/alexfayers/mcp-memory/issues/311)) ([40c913a](https://github.com/alexfayers/mcp-memory/commit/40c913af254b44673a9279ffacfeaeee2863adf7))


### Miscellaneous Chores

* sync shared files from llm-prompts-ci ([#303](https://github.com/alexfayers/mcp-memory/issues/303)) ([2912af2](https://github.com/alexfayers/mcp-memory/commit/2912af25821811ca22afd2d291e3d33489323284))
* sync shared files from llm-prompts-ci ([#306](https://github.com/alexfayers/mcp-memory/issues/306)) ([0296bd1](https://github.com/alexfayers/mcp-memory/commit/0296bd183f7ff063c9b2379a0f6551678445b584))
* sync shared files from llm-prompts-ci ([#316](https://github.com/alexfayers/mcp-memory/issues/316)) ([f80eb2d](https://github.com/alexfayers/mcp-memory/commit/f80eb2d8ff995833655a95e47b31c53812670071))
* sync shared files from llm-prompts-ci ([#317](https://github.com/alexfayers/mcp-memory/issues/317)) ([a162bb2](https://github.com/alexfayers/mcp-memory/commit/a162bb222f0ec9d2221bf29bc537f9267e72160d))
* sync shared files from llm-prompts-ci ([#318](https://github.com/alexfayers/mcp-memory/issues/318)) ([736c768](https://github.com/alexfayers/mcp-memory/commit/736c768843c95809ab8915b40e11a22efe2b5558))
* sync shared files from llm-prompts-ci ([#319](https://github.com/alexfayers/mcp-memory/issues/319)) ([91391a8](https://github.com/alexfayers/mcp-memory/commit/91391a826d7d72504c5929601051f7c7d2fd3df3))
* sync shared files from llm-prompts-ci ([#321](https://github.com/alexfayers/mcp-memory/issues/321)) ([77beb29](https://github.com/alexfayers/mcp-memory/commit/77beb29f840853c2553e2db2f280748ef6ac7ef3))
* sync shared files from llm-prompts-ci ([#322](https://github.com/alexfayers/mcp-memory/issues/322)) ([79c9d9a](https://github.com/alexfayers/mcp-memory/commit/79c9d9a9c4ea6840d9098c63c107b27e2c5fa84d))

## [0.8.0](https://github.com/alexfayers/mcp-memory/compare/v0.7.1...v0.8.0) (2026-11-30)


### Features

* **dream:** report token, turn and cost usage per pass ([#271](https://github.com/alexfayers/mcp-memory/issues/271)) ([17ea582](https://github.com/alexfayers/mcp-memory/commit/17ea582b0236f53a3187c3951daa16675bbd6edd))
* **rules:** surface memory conflicts to the user ([#272](https://github.com/alexfayers/mcp-memory/issues/272)) ([1329278](https://github.com/alexfayers/mcp-memory/commit/1329278e5781c2bef45d5cd16fe059c7d5c5935f))


### Bug Fixes

* **prompts:** trim tool descriptions ([#274](https://github.com/alexfayers/mcp-memory/issues/274)) ([e303700](https://github.com/alexfayers/mcp-memory/commit/e30370034e9875ce61a4c5e25300112232040f60))
* **telemetry:** drop the module parameter from the send contract ([#288](https://github.com/alexfayers/mcp-memory/issues/288)) ([c0b443d](https://github.com/alexfayers/mcp-memory/commit/c0b443d162fe1377701ccc1d6190f1a1e8767dbb))


### Miscellaneous Chores

* **deps:** lock file maintenance ([#289](https://github.com/alexfayers/mcp-memory/issues/289)) ([8cd340a](https://github.com/alexfayers/mcp-memory/commit/8cd340ad1a54d7abbcb2c2d9fc6889b094650fcc))
* **deps:** lock file maintenance ([#291](https://github.com/alexfayers/mcp-memory/issues/291)) ([ef21096](https://github.com/alexfayers/mcp-memory/commit/ef21096d2d43a1ada0197c3c688afc560d1d270a))
* sync shared files from llm-prompts-ci ([#277](https://github.com/alexfayers/mcp-memory/issues/277)) ([7f7f471](https://github.com/alexfayers/mcp-memory/commit/7f7f471af594c19b1dbd3bdf42e0e2b0e42c6ccc))
* sync shared files from llm-prompts-ci ([#286](https://github.com/alexfayers/mcp-memory/issues/286)) ([8140ded](https://github.com/alexfayers/mcp-memory/commit/8140dedd53b1314563bbb3444c60eb65e90f9efa))
* sync shared files from llm-prompts-ci ([#287](https://github.com/alexfayers/mcp-memory/issues/287)) ([a073260](https://github.com/alexfayers/mcp-memory/commit/a073260e4c48ba8ff88fc4d8bb4fd6356d4c09c6))
* sync shared files from llm-prompts-ci ([#292](https://github.com/alexfayers/mcp-memory/issues/292)) ([04cfc1a](https://github.com/alexfayers/mcp-memory/commit/04cfc1aee9f9f9a8cc1960c4accb2f9784d61075))
* sync shared files from llm-prompts-ci ([#294](https://github.com/alexfayers/mcp-memory/issues/294)) ([756bed2](https://github.com/alexfayers/mcp-memory/commit/756bed219fc2046d895bcca36842d0693dd9a431))
* sync shared files from llm-prompts-ci ([#295](https://github.com/alexfayers/mcp-memory/issues/295)) ([fea2378](https://github.com/alexfayers/mcp-memory/commit/fea237803b40a1898de0a39605861cf3d1b96c54))

## [0.7.1](https://github.com/alexfayers/mcp-memory/compare/v0.7.0...v0.7.1) (2026-11-29)


### Bug Fixes

* **dream:** keep on-disk tier configs when another process writes status ([#270](https://github.com/alexfayers/mcp-memory/issues/270)) ([78e75dd](https://github.com/alexfayers/mcp-memory/commit/78e75dd35e6b6c7e8748fb24341c9b63fe53ba46))

## [0.7.0](https://github.com/alexfayers/mcp-memory/compare/v0.6.0...v0.7.0) (2026-11-28)


### Features

* **audit:** clean up observation labels that repeat their date or provenance ([#251](https://github.com/alexfayers/mcp-memory/issues/251)) ([7e271f4](https://github.com/alexfayers/mcp-memory/commit/7e271f4d528d5e59dddbf5f57b7967aec59670f3))
* **cli:** add a --version flag that prints the installed version ([#266](https://github.com/alexfayers/mcp-memory/issues/266)) ([b669791](https://github.com/alexfayers/mcp-memory/commit/b669791c2cacec9e94e149192011083408c55f31))
* **cli:** add a teardown command that removes the service and the agent config entries ([#248](https://github.com/alexfayers/mcp-memory/issues/248)) ([03f806f](https://github.com/alexfayers/mcp-memory/commit/03f806f5aaca1b91220deb2bfccdcef946325eeb))
* **cli:** let teardown cover opencode and only the chosen agents ([#256](https://github.com/alexfayers/mcp-memory/issues/256)) ([ba4d4ab](https://github.com/alexfayers/mcp-memory/commit/ba4d4abe3b335675dae215cfca4a457f498acda2))
* **cli:** skip the background service when MCP_MEMORY_NO_SERVICE=1 ([#260](https://github.com/alexfayers/mcp-memory/issues/260)) ([663b15b](https://github.com/alexfayers/mcp-memory/commit/663b15b0057926a46cd3dfdc7a9fb75570681a5a))
* **hooks:** block memory writes from subagents ([#249](https://github.com/alexfayers/mcp-memory/issues/249)) ([8c6cf73](https://github.com/alexfayers/mcp-memory/commit/8c6cf73f9b7cc8b0cc8718a0047357924d0c73cf))
* **maintenance:** set retention windows per project scope ([#259](https://github.com/alexfayers/mcp-memory/issues/259)) ([27d22a3](https://github.com/alexfayers/mcp-memory/commit/27d22a3a0fec4071bd52ccf632b717d2fd1e6d33))
* **server:** suggest close entity names and show expected arguments on bad calls ([#264](https://github.com/alexfayers/mcp-memory/issues/264)) ([62aebe8](https://github.com/alexfayers/mcp-memory/commit/62aebe86759dcc59982032be046bab2d826ed47e))
* **storage:** strip redundant date, time and provenance labels on write ([#252](https://github.com/alexfayers/mcp-memory/issues/252)) ([41d272f](https://github.com/alexfayers/mcp-memory/commit/41d272feea760956baf8d4034f9ee0baea4f8fa1))

## [0.6.0](https://github.com/alexfayers/mcp-memory/compare/v0.5.0...v0.6.0) (2026-11-27)


### Features

* **hooks:** drop tracker and recall state once a rewind, /tree or compaction removes its point from the context ([#242](https://github.com/alexfayers/mcp-memory/issues/242)) ([c88b82a](https://github.com/alexfayers/mcp-memory/commit/c88b82a5a1132c55561dfa325834fba4c84e03c3))
* **hooks:** name the memories that strongly match each user message ([#245](https://github.com/alexfayers/mcp-memory/issues/245)) ([a8c07d1](https://github.com/alexfayers/mcp-memory/commit/a8c07d11c5884be9f0bd2c2b58d90688fd3c3a7b))
* **hooks:** recall observations anchored to a commit's patch-id ([#243](https://github.com/alexfayers/mcp-memory/issues/243)) ([7a8022b](https://github.com/alexfayers/mcp-memory/commit/7a8022bf7eeac091143a14b94942818725c0b0c0))
* **hooks:** recall observations from their triggers ([#239](https://github.com/alexfayers/mcp-memory/issues/239)) ([1ce2dc3](https://github.com/alexfayers/mcp-memory/commit/1ce2dc37aec26a405ffbd30951dfbc25f4b2540f))
* keep the database and state files under the shared llm-prompts root ([#237](https://github.com/alexfayers/mcp-memory/issues/237)) ([e19caaf](https://github.com/alexfayers/mcp-memory/commit/e19caaf67ce665a8f6b62f112b2593d560295eb5))
* **rules:** add a recall trigger when recording a do-not-run gotcha ([#244](https://github.com/alexfayers/mcp-memory/issues/244)) ([d864d87](https://github.com/alexfayers/mcp-memory/commit/d864d8759f6f86e21e5fe387c6c390fa12280a9f))
* **rules:** keep dates and provenance prefixes out of observation text ([#246](https://github.com/alexfayers/mcp-memory/issues/246)) ([ea879ef](https://github.com/alexfayers/mcp-memory/commit/ea879ef981923b11ffbbb9c33bc178ade6d85c47))
* **server:** warn when an entity's location belongs to another scope ([#255](https://github.com/alexfayers/mcp-memory/issues/255)) ([55725d7](https://github.com/alexfayers/mcp-memory/commit/55725d7931f1c2ca4f523151f60dc08bcd586a32))
* **visualise:** rebuild the visualiser around a searchable entity list ([#247](https://github.com/alexfayers/mcp-memory/issues/247)) ([43f7aae](https://github.com/alexfayers/mcp-memory/commit/43f7aaeda2ebf3bdee5cf052704309592eabcc55))
* **visualise:** vote from -3 to 3 on the dashboard ([#250](https://github.com/alexfayers/mcp-memory/issues/250)) ([21f5d09](https://github.com/alexfayers/mcp-memory/commit/21f5d09ee7365de58cf31b17d388dee3b9be73ac))


### Bug Fixes

* **ci:** pass the JS test files to node --test by glob ([#253](https://github.com/alexfayers/mcp-memory/issues/253)) ([324d3bf](https://github.com/alexfayers/mcp-memory/commit/324d3bfb1af029da1a20245fb0fe00566d74fd22))

## [0.5.0](https://github.com/alexfayers/mcp-memory/compare/v0.4.0...v0.5.0) (2026-11-26)


### Features

* **observations:** record where each observation came from ([#208](https://github.com/alexfayers/mcp-memory/issues/208)) ([3785a6f](https://github.com/alexfayers/mcp-memory/commit/3785a6f2d554a87ded9e7c7219f966bafce3d449))


### Miscellaneous Chores

* sync shared files from llm-prompts-ci ([#233](https://github.com/alexfayers/mcp-memory/issues/233)) ([0d43838](https://github.com/alexfayers/mcp-memory/commit/0d43838b972ac73c3997d9348902a4c88f3891fd))

## [0.4.0](https://github.com/alexfayers/mcp-memory/compare/v0.3.2...v0.4.0) (2026-11-24)


### Features

* add opencode install target ([#199](https://github.com/alexfayers/mcp-memory/issues/199)) ([6d9e691](https://github.com/alexfayers/mcp-memory/commit/6d9e691a0b347aae4666ad8f0403025b91566e48))
* **dream:** show the dream's progress live while waiting ([#204](https://github.com/alexfayers/mcp-memory/issues/204)) ([e28f2f9](https://github.com/alexfayers/mcp-memory/commit/e28f2f98387e908fcc7261de987a5770e309a9b6))


### Bug Fixes

* **dream:** match model ids by exact family and version (+1 more) ([#207](https://github.com/alexfayers/mcp-memory/issues/207)) ([5f36acc](https://github.com/alexfayers/mcp-memory/commit/5f36accfa8b6de4c1d0a45149ba39065b584a7a0))


### Miscellaneous Chores

* **deps:** update fayers-configs lock source ([#230](https://github.com/alexfayers/mcp-memory/issues/230)) ([b7fef37](https://github.com/alexfayers/mcp-memory/commit/b7fef3737f8730f7adebc5f5c95a70221e1c36ef))
* **deps:** update github actions ([#227](https://github.com/alexfayers/mcp-memory/issues/227)) ([e38ea13](https://github.com/alexfayers/mcp-memory/commit/e38ea133cfdcf86771bbd9309791024b704d8681))

## [0.3.2](https://github.com/alexfayers/mcp-memory/compare/v0.3.1...v0.3.2) (2026-11-23)


### Miscellaneous Chores

* **deps:** lock file maintenance ([#224](https://github.com/alexfayers/mcp-memory/issues/224)) ([35f05b5](https://github.com/alexfayers/mcp-memory/commit/35f05b513ca7ecff95123edbda44161a1a1b48d5))

## [0.3.1](https://github.com/alexfayers/mcp-memory/compare/v0.3.0...v0.3.1) (2026-11-22)


### Miscellaneous Chores

* **deps:** update github actions ([#221](https://github.com/alexfayers/mcp-memory/issues/221)) ([7f2b1aa](https://github.com/alexfayers/mcp-memory/commit/7f2b1aab2958b7b93efbac211f1ebc770c61b277))

## [0.3.0](https://github.com/alexfayers/mcp-memory/compare/v0.2.0...v0.3.0) (2026-11-21)


### Features

* **hooks:** skip the memory-review nudge when the server runs heavy dreaming ([#205](https://github.com/alexfayers/mcp-memory/issues/205)) ([18f61cd](https://github.com/alexfayers/mcp-memory/commit/18f61cd31e1233052f9c3c3736c69ece9858a75a))


### Bug Fixes

* **deps:** lock llm-prompts with the release tag in versions ([#217](https://github.com/alexfayers/mcp-memory/issues/217)) ([3965e0e](https://github.com/alexfayers/mcp-memory/commit/3965e0e76259541b0d506356c9d735ad0260b63a))


### Miscellaneous Chores

* sync shared files from llm-prompts-ci ([#219](https://github.com/alexfayers/mcp-memory/issues/219)) ([9202f89](https://github.com/alexfayers/mcp-memory/commit/9202f89ef376d56cfa37de33d2e8e7a8ef4d3b86))

## [0.2.0](https://github.com/alexfayers/mcp-memory/compare/v0.1.3...v0.2.0) (2026-11-20)


### Features

* **hooks:** require a task at stop only after wide work ([#213](https://github.com/alexfayers/mcp-memory/issues/213)) ([b1e4e91](https://github.com/alexfayers/mcp-memory/commit/b1e4e91915f692de418841889de5e08ca48dc048))

## [0.1.3](https://github.com/alexfayers/mcp-memory/compare/v0.1.2...v0.1.3) (2026-11-19)


### Bug Fixes

* **dream:** fall back to claude when pi cannot find the model (+1 more) ([#203](https://github.com/alexfayers/mcp-memory/issues/203)) ([f1a6cd8](https://github.com/alexfayers/mcp-memory/commit/f1a6cd8c1df7665eaaca6797e6b103980929dd43))


### Miscellaneous Chores

* sync shared files from llm-prompts-ci ([#201](https://github.com/alexfayers/mcp-memory/issues/201)) ([abaf602](https://github.com/alexfayers/mcp-memory/commit/abaf60258f81eb5d5ff7447da1ec5bc14877789a))

## [0.1.2](https://github.com/alexfayers/mcp-memory/compare/v0.1.1...v0.1.2) (2026-11-17)


### Miscellaneous Chores

* sync shared files from llm-prompts-ci ([#196](https://github.com/alexfayers/mcp-memory/issues/196)) ([b87e61c](https://github.com/alexfayers/mcp-memory/commit/b87e61c7382bb2a575f26c6d0901e634928cab46))

## [0.1.1](https://github.com/alexfayers/mcp-memory/compare/v0.1.0...v0.1.1) (2026-11-16)


### Miscellaneous Chores

* **deps:** lock file maintenance ([#194](https://github.com/alexfayers/mcp-memory/issues/194)) ([114db67](https://github.com/alexfayers/mcp-memory/commit/114db6729f695e688b1b514a3748a8137e59c89d))
* sync Copilot review rules from llm-prompts-ci ([#190](https://github.com/alexfayers/mcp-memory/issues/190)) ([b1deb37](https://github.com/alexfayers/mcp-memory/commit/b1deb377fb2b07179b85ad80f472389b6252d92b))
* sync shared files from llm-prompts-ci ([#191](https://github.com/alexfayers/mcp-memory/issues/191)) ([85bfea9](https://github.com/alexfayers/mcp-memory/commit/85bfea9a9caea87904324d5ed99b3ae4edc070cb))
* sync shared files from llm-prompts-ci ([#193](https://github.com/alexfayers/mcp-memory/issues/193)) ([c09119e](https://github.com/alexfayers/mcp-memory/commit/c09119e0211a65cd1fc1e6317875abb237c8a31c))
