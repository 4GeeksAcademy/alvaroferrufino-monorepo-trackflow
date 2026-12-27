CREATE TABLE IF NOT EXISTS public.task_dead_letter_queue (
    id BIGSERIAL PRIMARY KEY,
    task_id TEXT NOT NULL,
    task_name TEXT NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    error_message TEXT NOT NULL,
    payload_ref TEXT NOT NULL,
    failed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_task_dead_letter_queue_task_id_failed_at
    ON public.task_dead_letter_queue (task_id, failed_at);
