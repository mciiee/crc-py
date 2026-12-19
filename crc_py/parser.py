#!/usr/bin/env python3
from importlib.resources import files
from pathlib import Path

from dataclasses import dataclass
import re
from lark import Lark, Transformer, Token, ParseTree
from enum import Enum

from .ansi import AnsiEscapeCode, ansi_str
from .courses import GradeLetter, AtomicCourse, RangeCourse, Course, CourseConjunction, CourseDisjunction, AdjoinCourse, Grade

whitespace_p = re.compile(r'\s+')

# deps = 'MATH 162 AND PHYS 162 AND ENG 101 OR (HST 440/REL 440 AND PHIL 101 OR Subject "HST" BETWEEN 100 and 199 )'
# deps = 'Subject "HST" BETWEEN 101 and 199 OR HST 100 History of Kazakhstan (172) (B- and above)'
# deps = 'Subject "HST" BETWEEN 100 and 499 (638) (C- and above) OR Subject "ANT" BETWEEN 100 and 499 OR Subject "SOC" BETWEEN 100 and 499 OR ANT 302/REL 301 (B+ and above)'
# deps = 'Subject "HST" BETWEEN 100 and 499 (638) (C- and above) AND HST 281 OR Subject "ANT" BETWEEN 100 and 499 OR MATH 228A AND CSCI 222L OR KEK 231Q/PZDC 223B'

# print("-" * 10)
# print(f"Parsing course dependencies: \"{deps}\"")
# print("-" * 10)

# deps = '''
# (Subject "ANT" BETWEEN 100 and 199
# AND Subject "ANT" BETWEEN 200 and
# 299) OR (Subject "ANT" BETWEEN 100
# and 199 AND Subject "ANT" BETWEEN
# 200 and 299)'''


class CourseTransformer(Transformer):
    debug = False

    def set_debug(self, val: bool):
        self.debug = val

    def grade(self, grade_tokens):
        if self.debug:
            print(f"grade: {grade_tokens}")

        letter: GradeLetter = -1

        match grade_tokens[0]:
            case Token("LETTER", "A"):
                letter = GradeLetter.A
            case Token("LETTER", "B"):
                letter = GradeLetter.B
            case Token("LETTER", "C"):
                letter = GradeLetter.C
            case Token("LETTER", "D"):
                letter = GradeLetter.D
            case Token("LETTER", "F"):
                letter = GradeLetter.F
            case _:
                return None

        grade = Grade(letter)
        
        if len(grade_tokens) == 1:
            return grade

        match grade_tokens[1]:
            case Token("SIGN", "+"):
                grade.plusify()

            case Token("SIGN", "-"):
                grade.minusify()
        return grade

    def atomic_course(self, course):
        # print(f"atomic_course: {course}")
        match course:
            case [Token('COURSE_SUBJECT', subject), Token('COURSE_NUMBER', number)]:
                return AtomicCourse(subject, number)
            case _:
                raise RuntimeError(f"Failed to match atomic_course: {course}")

    def range_course(self, course):
        # print(f"range_course: {course}")
        range_course = RangeCourse("", 0, 0)

        match course:
            case [Token('COURSE_SUBJECT', subject), Token('RANGE_START', start), Token('RANGE_END', end)]:
                start_int = int(whitespace_p.split(start)[-1])
                end_int = int(whitespace_p.split(end)[-1])
                range_course = RangeCourse(subject, start_int, end_int)
            case _:
                raise RuntimeError(f"Failed to match range_course: {course}")
        if self.debug:
            print(f"range_course: {course} -> {range_course}")
        return range_course

    def simple_course(self, course) -> AdjoinCourse:
        adjoin_course = AdjoinCourse(set())

        match course:
            case [AtomicCourse(subj, code)] | AtomicCourse(subj, code):
                adjoin_course.append(AtomicCourse(subj, code))
            case [AdjoinCourse(courses)] | AdjoinCourse(courses):
                adjoin_course.add(courses)
            case [AtomicCourse(subj, code), *tail]:
                adjoin_course.append(course[0])
                adjoin_course.merge(self.simple_course(tail))
            case [AdjoinCourse(courses), *tail]:
                adjoin_course.add(courses)
                adjoin_course.merge(self.simple_course(tail))
            case _:
                raise RuntimeError(f"Failed to match simple_course: {course}")
      
        if self.debug:
            print(f"simple_course: {course} -> {adjoin_course}")
        return adjoin_course

    # TODO: Add grade handling
    def course(self, course_p: list[AdjoinCourse | Token]) -> Course:
        filtered_course = list(filter(lambda x: type(x) is not Grade, course_p))
        course = Course(filtered_course[0])

        if self.debug:
            print(f"\ncourse: \n {course_p} \n ->\n {course}\n")
        return course

    def expression(self, expr):
        if self.debug:
            print(f"expression:\n {expr}")
            print(" ->\n ", end="")

        match expr:
            case [singleton]:
                if self.debug:
                    print(singleton, "\n")
                return singleton

            case [left, Token('DISJUNCTION', _) as op, right]:
                result = CourseDisjunction(left, right)
                if self.debug:
                    print(result, "\n")
                return result

            case [left, Token('CONJUNCTION', _) as op, right]:
                result = CourseConjunction(left, right)
                if self.debug:
                    print(result, "\n")
                return result

            case _:
                raise RuntimeError(f"Failed to match expression: {expr}")


class Parser:
    debug: bool
    parser: Lark

    def __init__(self, filepath: str | Path | None = None, debug: bool = False):
        self.debug = debug

        if filepath is None:
            grammar = (files("crc_py") / "grammar" / "expr.lark").read_text(encoding="utf-8")
        else:
            with open(filepath, "r") as file:
                grammar = file.read()

        self.parser = Lark(grammar, start="expression")

    def parse(self, expr: str) -> ParseTree:
        return self.parser.parse(expr)

    def transform(self, expr: str, transformer=None):
        if transformer is None:
            transformer = CourseTransformer()
            transformer.set_debug(self.debug)

        tree = self.parse(expr)
        return transformer.transform(tree)

