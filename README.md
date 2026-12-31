# PAN-OS Red Team Check

**<https://paloredteam.masonlanders.com>**

Built by [Mason Landers](https://masonlanders.com), network security engineer.

A script that tests, from the network and with no firewall login, whether your own Palo Alto Networks firewall blocks what it should. It makes ordinary connections only: no exploits, password guessing or range scans. It needs only Python 3.9 or newer.

**Only test networks you own or have written permission to test.** Not affiliated with Palo Alto Networks.

## Use it

Connect to the network you want to test from, such as guest Wi-Fi:

```sh
git clone https://github.com/masonlanders/paloalto_redteam.git
cd paloalto_redteam
python3 redteam.py --from guest --firewall 192.168.20.1 --blocked 192.168.10.5:445
```

It lists every target and waits for you to type `yes`.

| Option | Tests |
|---|---|
| `--firewall HOST` | Whether admin ports and sign-in pages are reachable from here |
| `--blocked HOST:PORT` | Something that should not be reachable from here (repeatable) |
| `--egress HOST:PORT` | An outbound port that should be blocked, using your own outside server (repeatable) |
| `--eicar-url URL` | Whether the harmless EICAR test file is stopped, from your own `http://` server |
| `--allow-public` | Allows public addresses that you own |
| `--from NAME` | Label for the network you are on |
| `--json FILE` | Saves the results |
| `--pdf FILE.pdf` | Also save a PDF report styled like the website |
| `--pdf-light` | Light background in the PDF, better for printing |
| `--yes` | Skips the permission question |

See a [sample PDF report](https://paloredteam.masonlanders.com/sample-report.pdf) with made-up results.

## Results

- **FAIL:** it got through. The Traffic log shows which rule allowed it.
- **CHECK:** the result could mean more than one thing. Look in the logs.
- **PASS:** no answer. Usually the firewall dropped it, but a device that is off looks the same, so confirm in the log.

Exit code: `0` nothing got through, `1` something did, `2` the test did not run.

## Use it safely

- **You don't have to take our word for it.** [All of the code is public](https://github.com/masonlanders/paloalto_redteam), so you can read exactly what it does before you run it. It connects only to the targets it lists on screen before you type yes.
- **Only test networks you own** or have written permission to test. Testing someone else's can be a crime, even if nothing breaks. Work, school and shared networks count as someone else's.
- **Pick a quiet time.** The traffic is light, but your firewall may send alerts or block your computer's address for a while. Tell anyone who watches the logs.
- **Check the rules of any rented server** before you use it for outside tests, and use only your own.
- **Never weaken the firewall to make a test run.** If the test is blocked, that is the result.
- **The EICAR file is harmless, but it sets off antivirus.** The script reads it in memory and doesn't save it. Expect an alert, and remove the file from your server afterwards.
- **Keep results private.** They show what is reachable on your network.

## Limits

Not a full penetration test: it covers only the targets you list, over TCP. For known vulnerabilities, use the [PAN-OS Advisory Check](https://paloalto.masonlanders.com). To find the rule behind a failure, use the [PAN-OS Config Audit](https://github.com/masonlanders/paloalto_audit).

## Development

`report_pdf.py` is shared by both projects. Keep the two copies identical.

```sh
python3 -m unittest discover -s tests
```

Contributions that add exploits, password guessing or range scanning won't be accepted.

MIT license.
