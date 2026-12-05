# Reference examples for codescore. references/metrics.md gives the same examples, with the
# expected values in expected.json. Port each one to a new language to check its adapter.


def cost_nested(order, user):
    if order:
        if user.active:
            if order.total > 100:
                return 0
            else:
                return 5
        else:
            return 10
    return None


def cost_guarded(order, user):
    if not order:
        return None
    if not user.active:
        return 10
    if order.total > 100:
        return 0
    return 5


def mixed_operators(a, b, c, d):
    return a and b or c and d


def one_operator_run(a, b, c):
    if a and b and c:
        return 1
    return 0


def else_if_chain(x):
    if x == 1:
        return "one"
    elif x == 2:
        return "two"
    elif x == 3:
        return "three"
    else:
        return "many"


def dispatch(cmd):
    match cmd:
        case "start":
            run = 1
        case "stop":
            run = 0
        case _:
            run = -1
    return run


def nested_loops(xs):
    for x in xs:
        while x > 0:
            x -= 1


def handlers():
    try:
        work()
    except ValueError:
        return 1
    except KeyError:
        return 2
    finally:
        cleanup()


def lambda_ternary(xs):
    return sorted(xs, key=lambda x: x if x else 0)


def comprehension_filters(xs):
    return [x for x in xs if x > 0 if x < 9]


def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)


def outer(items):
    # A nested function is its own function. Its body does not count for outer.
    def inner(x):
        if x:
            return x

    return list(map(inner, items))


class Store:
    def get(self, key):
        return self.data.get(key)

    def put(self, key, value):

        # blank and comment lines are not code lines
        self.data[key] = value


def work():
    pass


def cleanup():
    pass
