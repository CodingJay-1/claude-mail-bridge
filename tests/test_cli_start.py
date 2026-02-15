"""
Test that start command kills all existing daemon processes.

IMPORTANT: This is a CRITICAL test that MUST pass!
===============================================

The `claude-remote-control start` command MUST kill all previously running
daemon processes before starting a new one. If this fails:

1. Multiple daemons will run simultaneously
2. Each daemon will poll for emails, causing race conditions
3. Email replies may be processed multiple times
4. Unpredictable behavior and hard-to-debug issues will occur

This test verifies that:
- Starting a new daemon kills all existing daemons
- Only ONE daemon exists after multiple start commands
- Orphaned daemons (from crashes, kills, etc.) are cleaned up

DO NOT skip or disable this test. It's essential for system stability.
"""
import subprocess
import time
import os
import signal


def count_daemon_processes():
    """Count the number of running daemon processes."""
    result = subprocess.run(
        ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
        capture_output=True, text=True
    )
    if result.returncode != 0 or not result.stdout.strip():
        return 0
    pids = result.stdout.strip().split('\n')
    return len(pids)


def kill_all_daemons():
    """Kill all daemon processes."""
    subprocess.run(['pkill', '-9', '-f', 'claude_remote_control.cli.*_run_daemon'],
                   capture_output=True)
    time.sleep(2)


def test_only_one_daemon_after_multiple_starts():
    """Test that running start multiple times results in only one daemon."""
    # Clean up first
    kill_all_daemons()
    assert count_daemon_processes() == 0, "Should start with no daemons"

    # Run start 3 times in sequence
    for i in range(3):
        print(f"Starting daemon {i+1}/3...")
        proc = subprocess.Popen(
            ['claude-remote-control', 'start'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        time.sleep(3)  # Give time for old daemons to be killed

        count = count_daemon_processes()
        print(f"  Daemon count: {count}")
        assert count == 1, f"After start #{i+1}, should have exactly 1 daemon, got {count}"

    # Final check
    final_count = count_daemon_processes()
    print(f"Final daemon count: {final_count}")
    assert final_count == 1, f"Should have exactly 1 daemon at the end, got {final_count}"

    # Cleanup
    kill_all_daemons()
    print("✓ test_only_one_daemon_after_multiple_starts passed")


def test_start_kills_orphaned_daemons():
    """Test that start can kill orphaned daemon processes (started without kill logic)."""
    # Clean up first
    kill_all_daemons()

    # Simulate old bug: start daemons that don't kill each other
    # We do this by starting them very quickly in parallel
    processes = []
    for _ in range(3):
        proc = subprocess.Popen(
            ['python', '-c',
             'import time; import subprocess; '
             'subprocess.run(["claude-remote-control", "start"]); '
             'time.sleep(60)'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        processes.append(proc)

    time.sleep(5)  # Wait for all to start

    # Check how many we have (could be 1-3 depending on timing)
    count_before = count_daemon_processes()
    print(f"Daemons before cleanup start: {count_before}")

    # Now run a normal start - it should kill all and leave exactly one
    subprocess.Popen(
        ['claude-remote-control', 'start'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    time.sleep(4)

    count_after = count_daemon_processes()
    print(f"Daemons after cleanup start: {count_after}")

    assert count_after == 1, f"Should have exactly 1 daemon after cleanup, got {count_after}"

    # Cleanup
    kill_all_daemons()
    for proc in processes:
        try:
            proc.kill()
        except:
            pass
    print("✓ test_start_kills_orphaned_daemons passed")


if __name__ == '__main__':
    print("Testing start command daemon management...")
    test_only_one_daemon_after_multiple_starts()
    test_start_kills_orphaned_daemons()
    print("\n✅ All tests passed!")
