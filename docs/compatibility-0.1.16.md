# Browser Harness 0.1.16 compatibility with AdsCrawl

Test date: **10 December 2026**, Asia/Shanghai. Production tests and remote cleanup verification ran approximately from 16:03 to 16:25.

Core browser connections and AdsCrawl-specific Cloud file transfers passed live checks. This is a scoped compatibility result, not a certification of every Harness helper or website workflow. Cloud Browser's default control-location flow was rejected by policy, and input interaction remained unverified.

## Environment

| Component | Version |
| --- | --- |
| Browser Harness | 0.1.16, installed unmodified from PyPI |
| Python | 3.12.9 |
| cdp-use | 1.4.5 |
| websockets | 15.0.1 |
| Pillow | 13.0.0 |
| Remote browser | Chrome/156.0.8078.36 |
| CDP | 1.3 |

The runner used a dedicated virtual environment, runtime directory, workspace, `BU_NAME`, and `BH_OWNER`. Telemetry was disabled. Each test used a newly created AdsCrawl resource; no existing browser profile or local Chrome was taken over. No Browser Use Cloud session was created.

Three temporary Remote CDP sessions and three disposable Cloud Browser profiles were created across the initial tests and follow-up checks. The test data was synthetic text. The public fixtures were [Selenium's web form](https://www.selenium.dev/selenium/web/web-form.html), its [download test page](https://www.selenium.dev/selenium/web/downloads/download.html), and example.com. A controlled `data:` page was also used on Remote CDP.

## Browser results

| Check | Temporary Remote CDP | Cloud Browser |
| --- | --- | --- |
| Official discovery and `BU_CDP_WS` connection | Passed | Passed using the runtime WSS endpoint |
| `BU_CDP_URL` HTTPS discovery with its embedded token | Passed on retest; first attempt timed out | Not tested; the workflow supplies WSS |
| List and reuse the existing tab | Passed; first run had a five-second `switch_tab()` timeout | Passed |
| Navigate and read DOM content | Controlled page passed; public-page acceptance incomplete | Selenium HTTPS form passed; title and H1 were Web form |
| AX-based location, mouse input, typing, and DOM verification | Passed on the controlled page; input and output both matched `compat-016-中文` | Default location flow returned `-32000 method blocked by cloud browser CDP policy`; input was not completed |
| PNG screenshot | Passed | Passed |
| Open, switch, and close a new tab | Passed; tab count 1 → 2 → 1 | Passed; tab count 1 → 2 → 1 |
| Keep the current page across CLI calls | Passed | Not separately checked |

### Remote CDP interaction evidence

The input was entered through CDP keyboard events, the button was clicked through mouse events, and the resulting text was read back before the screenshot.

![Remote CDP fixture with verified Chinese text input and output](validation/2026-12-10/remote-interaction.png)

### Cloud Browser HTTPS navigation evidence

This screenshot proves that the HTTPS form rendered and was captured. It is not evidence of successful Cloud Browser text entry.

![Selenium HTTPS form rendered in AdsCrawl Cloud Browser](validation/2026-12-10/cloud-https.png)

## File transfer: use the AdsCrawl-specific method

**The acceptance path for Cloud uploads is the AdsCrawl file lease API.** Local filesystem paths refer to the client machine and cannot provide file bytes to the remote browser.

The successful test used a raw CDP root connection alongside the Harness connection:

1. Request `AdsCrawl.getFileLease` on the root connection, without `sessionId`.
2. Upload bytes through `POST /cloud-browsers/{browserId}/sessions/{sessionId}/files`, with the API key and the CDP token, connection ID, and lease ID headers.
3. On a page session of the **same leased connection**, bind one returned `fileId` with `DOM.setFileInputFiles`, `backendNodeId`, and the current document's `loaderId`.
4. Read the normal browser `File` object and compare its bytes with the source.
5. Enable downloads on the root connection, trigger a browser download, list completed downloads, and retrieve the file through the official content endpoint.
6. Close the leased connection and check that the previous lease no longer works.

| Acceptance check | Observed result |
| --- | --- |
| Upload, bind, and read back the file | Passed; HTTP 200; all 44 bytes matched |
| Download and retrieve through the API | Passed; HTTP 200; all 42 bytes matched |
| Reuse the lease after its WebSocket closed | Rejected with HTTP 410, as expected |

See the [official file API guide](https://docs.adscrawl.net/guides/cloud-browser-cdp-files) for the complete request contract.

The default Harness local-path `upload_file()` was tested only as a diagnostic comparison. On Remote CDP, the call was accepted but reading the file content raised `NotFoundError`. On Cloud Browser, the native upload/download flow was rejected by policy. These failures identify an unadapted helper; they do **not** overturn the successful AdsCrawl-specific transfer result.

Calling `cdp('AdsCrawl.getFileLease')` through the default Harness helper was also rejected. The adapter must expose the required root-connection operation and keep that connection alive. The test used a separate raw connection for this purpose. A production `upload_file()` adapter is not yet included in this repository. The Cloud file API result should not be generalized to temporary Remote CDP file support, which was not tested through an equivalent API.

## Limitations and incomplete checks

- Cloud Browser rejected `data:` navigation and `Page.setDocumentContent`. Switching to a public HTTPS fixture allowed navigation, DOM reading, screenshots, and tab management to pass.
- The AX → DOM coordinate workflow on that HTTPS fixture was rejected. Follow-up tests did not isolate which command in the location sequence was rejected. This does not establish that every DOM or Input command is blocked.
- Intermittent TLS errors, connection resets, and WebSocket handshake timeouts occurred. Some retests succeeded; the final isolation/input checks did not complete.
- `switch_tab()` has a fixed five-second IPC wait in 0.1.16. `BH_IPC_TIMEOUT` increases the budgets for navigation and JavaScript calls, not that tab-switch wait.
- The example.com check read the expected title on Remote CDP, but a subsequent H1 query failed. Cloud attempts also encountered missing-element or navigation timeouts. The Cloud Selenium form check passed; the Remote Selenium follow-up was interrupted by transport errors.
- No result is claimed for login, cookie persistence, CAPTCHA, cross-origin iframes, long-running stability, load, large files, or the upstream domain-skills catalog.

Per-check assertions determine the outcome. A CLI exit code of zero did not mean that all checks in that process passed.

## Cleanup verification

- All three temporary Remote CDP sessions were deleted; the final active-session list was empty.
- All three test Cloud Browser profiles reached `runtime.status: stopped`, were deleted, and subsequently returned HTTP 404.
- The final Cloud Browser running count was zero. Pre-existing profiles and their stopped states matched the baseline.
- All 23 recorded Harness/CLI PIDs and the recovery-cleanup process exited. No test TCP listeners or Unix sockets remained.
- The dedicated virtual environment, dependency cache, state files, runtime files, and temporary upload files were removed.
- No HTTP/preview server, simulator, or container was started.

Transport failures temporarily interrupted two cleanup confirmations. The runner performed follow-up stop/delete requests and verified final API state before concluding the task. Disconnecting CDP alone was never treated as session cleanup.

The [machine-readable summary](validation/2026-12-10/results.json) records the outcomes without credentials, signed URLs, session IDs, or account profile IDs. Screenshots contain only test fixtures.

## Integration implications

Use official WebSocket discovery for the documented quick start. Newly created tabs were verified on both browser workflows, so they no longer need a blanket “untested” warning for this version and test scope. Use the AdsCrawl file lease contract for uploads/downloads. Retain the Cloud interaction and transport limitations until further targeted testing resolves them.

Sources: [Browser Harness v0.1.16](https://github.com/browser-use/browser-harness/releases/tag/v0.1.16), [Remote CDP](https://docs.adscrawl.net/concepts/remote-cdp), [Cloud file API](https://docs.adscrawl.net/guides/cloud-browser-cdp-files).
