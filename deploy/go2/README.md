# Go2 link and dry-run client

The existing Go2 user service `tap-link` opens a reverse SSH tunnel from A100-2 loopback port 28722 to Go2 SSH. Check it on Go2 with `systemctl --user status tap-link`. Both hosts keep keys and pinned host identities in `~/.ssh/tap-link/`. A100-2 uses the restricted `tap-go2` alias for `tap-reader`, `tap-camera` and `tap-cloud`.

The client also needs a policy connection on Go2 port 8780. The Mac local launcher supplies it automatically. For A100-2, if the port is not already forwarded, run `ssh -N -o ExitOnForwardFailure=yes -L 8780:127.0.0.1:8780 yxgn-a100-2` on Go2 with a separately authorized SSH alias.

Check `curl -fsS http://127.0.0.1:8780/health` and set a goal in the console. From the Go2 checkout run `deploy/go2/run_thin_client.sh --steps 5`. It reads `http://127.0.0.1:8090/snapshot.jpg`, uploads frames and prints decisions without executing motion. Override `--server` or `--image-url` as needed.
