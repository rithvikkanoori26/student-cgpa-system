# model_utils.py

def calculate_semester_gpa(marks, credits, passmarks, subjects):
    total_points = 0
    total_credits = 0
    result_list = []
    failed_subjects = []

    for sub, m, c, p in zip(subjects, marks, credits, passmarks):
        if m >= p:
            if m >= 90:
                gp = 10
            elif m >= 80:
                gp = 9
            elif m >= 70:
                gp = 8
            elif m >= 60:
                gp = 7
            elif m >= 50:
                gp = 6
            else:
                gp = 5

            total_points += gp * c
            total_credits += c
            result_list.append((sub, "Passed", gp))
        else:
            result_list.append((sub, "Failed", 0))
            failed_subjects.append(sub)

    gpa = round(total_points / total_credits, 2) if total_credits > 0 else 0

    # Subject-wise motivation
    motivation = {}
    for sub in failed_subjects:
        motivation[sub] = (
            f"You can improve in {sub}. "
            "Revise lecture notes, solve previous papers and practice daily."
        )

    # Overall performance
    if gpa >= 8:
        performance = "Excellent performance! Keep pushing to maintain this 🔥"
    elif gpa >= 6:
        performance = "Good performance. With more consistency you can reach 8+ 💪"
    else:
        performance = "Performance is low, but you can bounce back. Start with basics 🚀"

    return gpa, result_list, performance, motivation


def calculate_overall_cgpa(semester_gpas, semester_credits):
    total_points = 0
    total_credits = 0
    for g, c in zip(semester_gpas, semester_credits):
        total_points += g * c
        total_credits += c

    if total_credits == 0:
        return 0

    return round(total_points / total_credits, 2)


def required_gpa_for_target(current_cgpa, completed_credits,
                            target_cgpa, total_credits):
    """
    Return required average GPA in remaining credits to hit target CGPA.
    If impossible, return None.
    """
    remaining_credits = total_credits - completed_credits
    if remaining_credits <= 0:
        return None

    required_total_points = target_cgpa * total_credits
    current_points = current_cgpa * completed_credits
    needed_points = required_total_points - current_points
    required_gpa = needed_points / remaining_credits

    if required_gpa > 10:
        return None

    return round(required_gpa, 2)


def placement_eligibility(cgpa, has_backlogs, min_cgpa=7.0):
    if has_backlogs:
        return (
            False,
            "Not eligible now: clear all backlogs to be eligible for placements."
        )
    if cgpa >= min_cgpa:
        return True, "You are eligible for most campus placements. Great work! 🎯"
    if cgpa >= 6:
        return (
            False,
            "Borderline CGPA. Improve to 7.0+ to be safe for placements."
        )
    return (
        False,
        "CGPA is low. Focus on next semesters and skill development (DSA, projects)."
    )
