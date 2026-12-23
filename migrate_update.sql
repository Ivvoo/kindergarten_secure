BEGIN;
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS first_name VARCHAR(100);
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS last_name VARCHAR(100);
CREATE TABLE IF NOT EXISTS public.groups (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    name_key VARCHAR(50) NOT NULL UNIQUE
);
ALTER TABLE public.children ADD COLUMN IF NOT EXISTS group_id INTEGER REFERENCES public.groups(id);
CREATE INDEX IF NOT EXISTS ix_children_group_id ON public.children(group_id);
INSERT INTO public.groups(name, name_key)
SELECT min(btrim(group_name)), lower(translate(btrim(group_name),'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ','абвгдеёжзийклмнопрстуфхцчшщъыьэюя'))
FROM public.children
WHERE group_id IS NULL AND nullif(btrim(group_name),'') IS NOT NULL
GROUP BY lower(translate(btrim(group_name),'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ','абвгдеёжзийклмнопрстуфхцчшщъыьэюя'))
ON CONFLICT DO NOTHING;
UPDATE public.children c SET group_id=g.id, group_name=g.name
FROM public.groups g WHERE c.group_id IS NULL AND lower(translate(btrim(c.group_name),'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ','абвгдеёжзийклмнопрстуфхцчшщъыьэюя'))=g.name_key;
COMMIT;
