import os
import sys


def main(args):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chemistry_project.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as error:
        raise ImportError(
            "Django is not installed. Install the requirements with "
            "'python -m pip install -r requirements.txt'."
        ) from error
    execute_from_command_line([sys.argv[0], *args])


if __name__ == "__main__":
    main(sys.argv[1:])
