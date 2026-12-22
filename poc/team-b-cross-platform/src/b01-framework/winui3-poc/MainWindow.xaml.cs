using System;
using Microsoft.UI.Xaml;

namespace WinUI3Poc;

public sealed partial class MainWindow : Window
{
    public MainWindow()
    {
        this.InitializeComponent();
    }

    private void OnCheckNativeClick(object sender, RoutedEventArgs e)
    {
        var docsPath = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        StatusText.Text = $"Native API OK: {docsPath}";
    }
}
