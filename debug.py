"""Run the project checker directly for use with a debugger."""

from fulldoc import ProjectParser

project_parser = ProjectParser()
project_parser.check()
