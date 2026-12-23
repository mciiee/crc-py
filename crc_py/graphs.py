from typing import Tuple
import json
from collections.abc import Iterator
from itertools import product

from .parser import Parser, Course, CourseConjunction, CourseDisjunction, AdjoinCourse, AtomicCourse

type CourseDependency = Course | CourseConjunction | CourseDisjunction


class AdjacencyList:
    hmap: dict[str, CourseDependency | None]

    def __init__(self, course_combinations: list[Tuple[str, CourseDependency | None]] | None = None) -> None:
        if course_combinations is None:
            course_combinations = []
        self.hmap = dict()
        for entry, prereqs in course_combinations:
            self.add_entry_prereq(entry, prereqs)

    def add_entry_prereq(self, course: str, prerequisites: CourseDependency | None):
        self.hmap[course] = prerequisites

    def lookup(self, course: Course) -> CourseDependency | None:
        if course.code() in self.hmap:
            return self.hmap[course.code()]

        return None

    def __repr__(self) -> str:
        ret = "[AdjacencyList] {"
        for key in self.hmap:
            ret += f"  {key}: {self.hmap[key]}\n"

        ret += "}"
        return ret


def possible_path(expression: Course | CourseConjunction | CourseDisjunction) -> Iterator[list[Course]]:
    match expression:
        case Course(_) as course:
            yield [course]
        case CourseConjunction(left=left, right=right):
            lpath = list(possible_path(left))
            rpath = list(possible_path(right))
            for left in lpath:
                for right in rpath:
                    yield left + right

        case CourseDisjunction(left=left, right=right):
            yield from possible_path(left)
            yield from possible_path(right)
        case _:
            raise RuntimeError(f"Unsupported prerequisite expression: {expression!r}")


def possible_paths(dependencies: AdjacencyList, course: Course) -> Iterator[set[str]]:
    dep = dependencies.lookup(course)
    match dep:
        case None:
            yield set()
        case _:
            for course_deps in possible_path(dep):
                alternatives = [
                    list(possible_paths(dependencies, crs)) for crs in course_deps
                ]
                for combo in product(*alternatives):
                    ret: set[str] = {crs.code() for crs in course_deps}
                    for tdeps in combo:
                        ret.update(tdeps)
                    yield ret


def show(code, sep, parser, deps):
    print(f"{code} {sep} {parser.transform(deps)}")


def main() -> None:
    # grammar_filepath = r"grammar/Expr.g4"
    # deps = 'CSCI 235 OR ECON 318 OR CSCI 344 OR PETE 410 OR CSCI 447 OR (HST 440/REL 440 AND PHIL 101 AND Subject "HST" BETWEEN 100 and 199)'
    # deps = 'FRE 201 Intermediate French I (C- and above)'

    parser = Parser()

    db = AdjacencyList()

    with open(r"courses/courses-nokaz.json", "r") as file:
        courses = json.load(file)
        for course in courses:
            code = course["code"]
            course_code = parser.transform(code)
            prepreqs = course["Prerequisites"]
            # coreqs = course["Corequisites"]
            # antireqs = course["Antirequisites"]
            if prepreqs is not None:
                prereq = parser.transform(prepreqs)
                db.add_entry_prereq(course_code.code(), prereq)
            else:
                db.add_entry_prereq(course_code.code(), None)


    course = Course(AdjoinCourse({AtomicCourse("MATH", "510")}))
    # course = Course.new_atomic("MATH", "273")
    # course = Course.new_atomic("ECON", "211")
    course = Course.new_atomic("MATH", "407")

    # breakpoint()
    for path in possible_paths(db, course):
        print(f"[Trans closure] {course}: {path}")


if __name__ == "__main__":
    main()
