# Existing ownership state

One command owns one process, one output reader and, on Windows, one job
handle. The last poll is a snapshot, not a guarantee of liveness. A missing
target ends the stop attempt, not the obligation to wait and finish the
reader. Ownership never transfers to another process. No data is persisted.
