// The C# port of fixtures/python/examples.py. expected.json holds the values.
// comprehension_filters has no C# form with the same rules (a LINQ query is a chain of calls), so it is omitted.
using System;
using System.Collections.Generic;
using System.Linq;

namespace Codescore.Fixtures;

public class Examples
{
    public int CostNested(Order order, User user)
    {
        if (order != null)
        {
            if (user.Active)
            {
                if (order.Total > 100)
                {
                    return 0;
                }
                else
                {
                    return 5;
                }
            }
            else
            {
                return 10;
            }
        }
        return -1;
    }

    public int CostGuarded(Order order, User user)
    {
        if (order == null)
            return -1;
        if (!user.Active)
            return 10;
        if (order.Total > 100)
            return 0;
        return 5;
    }

    public bool MixedOperators(bool a, bool b, bool c, bool d)
    {
        return a && b || c && d;
    }

    public int OneOperatorRun(bool a, bool b, bool c)
    {
        if (a && b && c)
            return 1;
        return 0;
    }

    public string ElseIfChain(int x)
    {
        if (x == 1)
            return "one";
        else if (x == 2)
            return "two";
        else if (x == 3)
            return "three";
        else
            return "many";
    }

    public int Dispatch(string cmd)
    {
        int run;
        switch (cmd)
        {
            case "start":
                run = 1;
                break;
            case "stop":
                run = 0;
                break;
            default:
                run = -1;
                break;
        }
        return run;
    }

    public void NestedLoops(int[] xs)
    {
        foreach (var x in xs)
        {
            var y = x;
            while (y > 0)
                y--;
        }
    }

    public void Handlers()
    {
        try
        {
            Work();
        }
        catch (ArgumentException)
        {
            return;
        }
        catch (KeyNotFoundException)
        {
            return;
        }
        finally
        {
            Cleanup();
        }
    }

    public IEnumerable<int> LambdaTernary(int[] xs)
    {
        return xs.OrderBy(x => x != 0 ? x : 0);
    }

    public int Factorial(int n)
    {
        if (n <= 1)
            return 1;
        return n * Factorial(n - 1);
    }

    public List<int> Outer(int[] items)
    {
        // A local function is its own function. Its body does not count for Outer.
        int Inner(int x)
        {
            if (x != 0)
                return x;
            return 0;
        }

        return items.Select(Inner).ToList();
    }

    private void Work() { }

    private void Cleanup() { }
}

public class Store
{
    private readonly Dictionary<string, int> data = new();

    public int Get(string key)
    {
        return data.GetValueOrDefault(key);
    }

    public void Put(string key, int value)
    {

        // blank and comment lines are not code lines
        data[key] = value;
    }
}

public record Order(int Total);

public record User(bool Active);
