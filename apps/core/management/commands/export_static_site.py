import shutil
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.test import Client
from apps.academics.models import AcademicClass
from apps.teachers.models import TeacherProfile


class Command(BaseCommand):
    help = 'Exports public pages and static assets into dist/ for static Netlify hosting.'

    def handle(self, *args, **options):
        dist_dir = Path(settings.BASE_DIR) / 'dist'
        if dist_dir.exists():
            shutil.rmtree(dist_dir)
        dist_dir.mkdir(parents=True, exist_ok=True)

        # Copy static assets to dist/static
        static_src = Path(settings.BASE_DIR) / 'static'
        static_dst = dist_dir / 'static'
        if static_src.exists():
            shutil.copytree(static_src, static_dst)

        client = Client(HTTP_HOST='localhost')

        routes = [
            ('/', 'index.html'),
            ('/teachers/', 'teachers/index.html'),
            ('/fbise-resources/', 'fbise-resources/index.html'),
        ]

        for cls in AcademicClass.objects.all():
            routes.append((f'/classes/{cls.id}/', f'classes/{cls.id}/index.html'))

        for teacher in TeacherProfile.objects.filter(is_active_teacher=True):
            routes.append((f'/teachers/{teacher.id}/', f'teachers/{teacher.id}/index.html'))

        exported = 0
        for url, rel_path in routes:
            resp = client.get(url)
            if resp.status_code == 200:
                out_file = dist_dir / rel_path
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_bytes(resp.content)
                exported += 1

        self.stdout.write(self.style.SUCCESS(f'Exported {exported} static pages + assets to {dist_dir}'))
