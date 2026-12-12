using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Azure.Functions.Worker;
using Notifications.Functions.Subscriptions;

namespace Notifications.Functions.Tests;

public sealed class FunctionSwitchContractTests
{
    [Fact]
    public void LinuxSwitchesReferenceCompiledFunctionsWithCompatibleNames()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root is not null && !File.Exists(Path.Combine(root.FullName, "infra", "terraform", "function-switches.json")))
            root = root.Parent;
        Assert.NotNull(root);
        var path = Path.Combine(root.FullName, "infra", "terraform", "function-switches.json");
        var names = JsonSerializer.Deserialize<string[]>(File.ReadAllText(path));
        Assert.NotNull(names);
        Assert.Equal(3, names.Length);
        Assert.Equal(names.Length, names.Distinct(StringComparer.Ordinal).Count());

        var compiled = typeof(SubscriptionFunctions).Assembly.GetTypes()
            .SelectMany(type => type.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static))
            .Select(method => method.GetCustomAttribute<FunctionAttribute>()?.Name)
            .Where(name => name is not null)
            .ToHashSet(StringComparer.Ordinal);
        foreach (var name in names)
        {
            Assert.Matches(new Regex("^[A-Z][a-zA-Z0-9]*$", RegexOptions.CultureInvariant), name);
            Assert.Contains(name, compiled);
        }
        Assert.DoesNotContain("register-subscription", compiled);
        Assert.DoesNotContain("revoke-subscription", compiled);

        using var localSettings = JsonDocument.Parse(File.ReadAllText(Path.Combine(root.FullName, "backend", "notifications-functions", "src", "Notifications.Functions", "local.settings.example.json")));
        var configured = localSettings.RootElement.GetProperty("Values").EnumerateObject()
            .Where(setting => setting.Name.StartsWith("AzureWebJobs.", StringComparison.Ordinal) && setting.Name.EndsWith(".Disabled", StringComparison.Ordinal))
            .Select(setting => setting.Name["AzureWebJobs.".Length..^".Disabled".Length])
            .OrderBy(name => name, StringComparer.Ordinal)
            .ToArray();
        Assert.Equal(names.OrderBy(name => name, StringComparer.Ordinal), configured);
    }

    [Fact]
    public void RenamingInternalFunctionsPreservesHttpRoutes()
    {
        var methods = typeof(SubscriptionFunctions).GetMethods(BindingFlags.Public | BindingFlags.Instance);
        var register = methods.Single(method => method.GetCustomAttribute<FunctionAttribute>()?.Name == "RegisterSubscription");
        var revoke = methods.Single(method => method.GetCustomAttribute<FunctionAttribute>()?.Name == "RevokeSubscription");
        Assert.Contains("subscriptions", register.GetParameters().SelectMany(parameter => parameter.GetCustomAttributesData()).SelectMany(attribute => attribute.NamedArguments)
            .Where(argument => argument.MemberName == "Route").Select(argument => argument.TypedValue.Value?.ToString()));
        Assert.Contains("subscriptions", revoke.GetParameters().SelectMany(parameter => parameter.GetCustomAttributesData()).SelectMany(attribute => attribute.NamedArguments)
            .Where(argument => argument.MemberName == "Route").Select(argument => argument.TypedValue.Value?.ToString()));
    }
}
