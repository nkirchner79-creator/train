# Self-Validation Review — Lesson `01-netmiko-connect-read`

## Walkthrough outcome
- exit_code: 0
- elapsed_seconds: 2.6
- session_score: 100.0
- attempts_recorded: 4

## Per-check breakdown
| check_id | grade (0-5) | elapsed_ms |
|---|---|---|
| intro:1 | 5 | 0 |
| intro:2 | 5 | 0 |
| hands-on:1 | 5 | 0 |
| hands-on:2 | 5 | 0 |

## Audio cue firings (from NETTRAIN_AUDIO_TRACE)
```
2026-05-05T11:13:20.205 correct
2026-05-05T11:13:20.206 next_item
2026-05-05T11:13:20.822 correct
2026-05-05T11:13:20.823 next_item
2026-05-05T11:13:20.823 next_section
2026-05-05T11:13:20.840 correct
2026-05-05T11:13:20.840 next_item
2026-05-05T11:13:20.857 correct
2026-05-05T11:13:20.857 next_item
2026-05-05T11:13:20.857 next_section
2026-05-05T11:13:20.872 lesson_complete
2026-05-05T11:13:20.872 streak
2026-05-05T11:13:40.236 correct
2026-05-05T11:13:40.237 next_item
2026-05-05T11:13:40.252 correct
2026-05-05T11:13:40.253 next_item
2026-05-05T11:13:40.253 next_section
2026-05-05T11:13:40.867 correct
2026-05-05T11:13:40.867 next_item
2026-05-05T11:13:40.895 correct
2026-05-05T11:13:40.895 next_item
2026-05-05T11:13:40.895 next_section
2026-05-05T11:13:40.911 lesson_complete
2026-05-05T11:13:40.911 streak

```

## Embedded assistant probe
- query: "What does Netmiko's send_config_set return?"
- elapsed_seconds: 3.9
- exit_code: 1
- response_first_400_chars:
```

```
- stderr_tail:
```
e-packages/anthropic/_base_client.py", line 1146, in request
    raise self._make_status_error_from_response(err.response) from None
anthropic.RateLimitError: Error code: 429 - {'type': 'error', 'error': {'type': 'rate_limit_error', 'message': 'Error'}, 'request_id': 'req_011Caje34wvTUdaN9q2dhmaH'}

```

## Diagram render probe
- file: assets/diagrams/01-netmiko-flow.mmd
- exit_code: 0
- stdout_tail:
```
/home/nathan/.nettrain/render-cache/c7caa8d48e4c90a4.svg

```
- stderr_tail:
```

```

## stdout from lesson run (last 2 KB)
```
     
 }                                                                              
 with ConnectHandler(**dev) as conn:                                            
     out = conn.send_command("show version")                                    
     print(out)                                                                 
                                                                                

Two important behaviours:                                                       

 1 On connect Netmiko sends terminal length 0 so output isn't paused with       
   --More--.                                                                    
 2 send_command polls until it sees the device prompt regex, then returns. If   
   the device pauses (rare on show commands), you can switch to                 
   send_command_timing which uses inter-output silence as a stop signal.        

Reference                                                                       

 • python/lessons/01_netmiko_show.py in this repo (legacy script form)          
 • ipspace post netmiko-overview                                                

============================================
  Section: Why a library, not raw paramiko
============================================

   (mcq)
  Which transport does Netmiko default to?
    1. telnet
    2. SSH
    3. NETCONF
    4. RESTCONF
>   ✓ correct (5/5) — exact match

   (short)
  What argument tells Netmiko which platform driver to use?
>   ✓ correct (5/5) — exact match

==============================================
  Section: Run show version on a fake device
==============================================

   (regex)
  Paste the value you'd pass for device_type to a Cisco IOS-XE box.
>   ✓ correct (5/5) — regex matched

   (short)
  Why does Netmiko send ' terminal length 0' on connect?
>   ✓ correct (5/5) — exact match

========================================
  Lesson complete — 4/4 (100%)
========================================

```

## stderr from lesson run (last 1 KB, if any)
```
(empty)
```

## Friction & gaps observed (for DevTalk Round 5 to react to)

- [ ] UI clarity — was each prompt obvious without context?
- [ ] Sound mapping — did the right cue fire for each branch?
- [ ] Diagram visibility — could a learner find the rendered SVG?
- [ ] Assistant utility — was the answer correct and grounded?
- [ ] Content gaps — places where the lesson required guessing
- [ ] Pacing — any section too short / too long / out of order

## Asks for DevTalk Round 5 (validation)

1. Read this review; what's the single highest-leverage fix?
2. For each friction item, agree / disagree / different framing?
3. Should the validation walkthrough itself become a permanent test (`tests/test_lesson_walkthrough.py`)?
